import os
import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_hospital.db"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    import app.database as db_module
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))
    db_module.init_db()
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_health_and_metrics(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "healthy"}

    metrics_res = client.get("/metrics")
    assert metrics_res.status_code == 200
    assert "http_requests_total" in metrics_res.text


def test_authentication_and_rbac_enforcement(client):
    unauth = client.get("/patients", follow_redirects=False)
    assert unauth.status_code == 303
    assert unauth.headers["location"] == "/login"

    bad_login = client.post("/login", data={"username": "reception", "password": "wrong"})
    assert bad_login.status_code == 401

    ok_login = client.post("/login", data={"username": "reception", "password": "recep123"}, follow_redirects=False)
    assert ok_login.status_code == 303

    forbidden_admin = client.get("/doctors")
    assert forbidden_admin.status_code == 403

    forbidden_doctor = client.get("/doctor/workspace")
    assert forbidden_doctor.status_code == 403


def test_patient_crud_and_soft_deactivation(client):
    client.post("/login", data={"username": "reception", "password": "recep123"})

    create_res = client.post(
        "/patients/create",
        data={
            "full_name": "Luka Babic",
            "date_of_birth": "1992-07-15",
            "contact_info": "+385 99 222 3344",
            "address": "Zadarska 10, Zadar",
        },
        follow_redirects=True,
    )
    assert "Luka Babic" in create_res.text

    search_res = client.get("/patients?q=Luka")
    assert "Luka Babic" in search_res.text
    assert "Petar Maric" not in search_res.text

    edit_res = client.post(
        "/patients/2/edit",
        data={
            "full_name": "Luka Babic",
            "date_of_birth": "1992-07-15",
            "contact_info": "+385 99 999 8888",
            "address": "Nova Adresa 22, Zadar",
        },
        follow_redirects=True,
    )
    assert "+385 99 999 8888" in edit_res.text

    deact_res = client.post("/patients/2/deactivate", follow_redirects=True)
    assert "Deactivated" in deact_res.text


def test_appointment_double_booking_prevention(client):
    client.post("/login", data={"username": "reception", "password": "recep123"})

    first = client.post(
        "/appointments/create",
        data={
            "patient_id": 1,
            "doctor_id": 1,
            "appointment_date": "2026-12-20",
            "appointment_time": "10:00",
            "reason": "Routine Checkup",
        },
        follow_redirects=True,
    )
    assert first.status_code == 200
    assert "Routine Checkup" in first.text

    conflict = client.post(
        "/appointments/create",
        data={
            "patient_id": 1,
            "doctor_id": 1,
            "appointment_date": "2026-12-20",
            "appointment_time": "10:00",
            "reason": "Duplicate Slot",
        },
    )
    assert conflict.status_code == 409
    assert "Scheduling conflict" in conflict.text


def test_doctor_medical_record_and_csv_export(client):
    client.post("/login", data={"username": "reception", "password": "recep123"})
    client.post(
        "/appointments/create",
        data={
            "patient_id": 1,
            "doctor_id": 1,
            "appointment_date": "2026-12-21",
            "appointment_time": "11:30",
            "reason": "Chest Pain",
        },
    )
    client.get("/logout")

    client.post("/login", data={"username": "doctor", "password": "doc123"})
    rec_res = client.post(
        "/doctor/records/create",
        data={
            "patient_id": 1,
            "appointment_id": 1,
            "visit_date": "2026-12-21",
            "diagnosis": "Mild Hypertension",
            "notes": "Prescribed lifestyle adjustments and follow-up in 30 days.",
        },
        follow_redirects=True,
    )
    assert "Mild Hypertension" in rec_res.text

    csv_res = client.get("/doctor/export-csv")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "Mild Hypertension" in csv_res.text
    assert "Petar Maric" in csv_res.text