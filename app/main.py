import csv
import io
import os
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, Request, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from app.database import get_connection, init_db, hash_password, verify_password
from app.auth import get_current_user, require_login, require_roles


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Hospital Management System", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET", "medcore-dev-secret-key-2026"),
)

Instrumentator().instrument(app).expose(app, endpoint="/metrics")

templates = Jinja2Templates(directory="app/templates")


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/", response_class=HTMLResponse)
def root(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    return templates.TemplateResponse(request, "login.html", {"user": None, "error": None})


@app.post("/login", response_class=HTMLResponse)
def login_submit(request: Request, username: str = Form(...), password: str = Form(...)):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM users WHERE username = ?", (username,))
    user_row = cur.fetchone()
    conn.close()

    if not user_row or not verify_password(password, user_row["password_hash"]):
        return templates.TemplateResponse(
            request,
            "login.html",
            {"user": None, "error": "Invalid username or password."},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    request.session["user"] = {
        "id": user_row["id"],
        "username": user_row["username"],
        "role": user_row["role"],
        "full_name": user_row["full_name"],
        "doctor_id": user_row["doctor_id"],
    }
    return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    user = require_login(request)
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM patients WHERE is_active = 1")
    active_patients = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM doctors WHERE is_active = 1 AND is_available = 1")
    available_doctors = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM appointments WHERE status = 'scheduled'")
    scheduled_appointments = cur.fetchone()[0]
    conn.close()

    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "user": user,
            "stats": {
                "active_patients": active_patients,
                "available_doctors": available_doctors,
                "scheduled_appointments": scheduled_appointments,
            },
        },
    )


@app.get("/patients", response_class=HTMLResponse)
def list_patients(request: Request, q: str = ""):
    user = require_roles(request, ["receptionist", "admin"])
    conn = get_connection()
    cur = conn.cursor()
    if q.strip():
        like_q = f"%{q.strip()}%"
        cur.execute(
            "SELECT * FROM patients WHERE full_name LIKE ? OR contact_info LIKE ? ORDER BY id DESC",
            (like_q, like_q),
        )
    else:
        cur.execute("SELECT * FROM patients ORDER BY id DESC")
    patients = cur.fetchall()
    conn.close()
    return templates.TemplateResponse(
        request,
        "patients.html",
        {"user": user, "patients": patients, "query": q},
    )


@app.post("/patients/create")
def create_patient(
    request: Request,
    full_name: str = Form(...),
    date_of_birth: str = Form(...),
    contact_info: str = Form(...),
    address: str = Form(...),
):
    require_roles(request, ["receptionist", "admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO patients (full_name, date_of_birth, contact_info, address, is_active) VALUES (?, ?, ?, ?, 1)",
        (full_name.strip(), date_of_birth, contact_info.strip(), address.strip()),
    )
    conn.commit()
    conn.close()
    return RedirectResponse(url="/patients", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/patients/{patient_id}/edit", response_class=HTMLResponse)
def edit_patient_page(request: Request, patient_id: int):
    user = require_roles(request, ["receptionist", "admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM patients WHERE id = ?", (patient_id,))
    patient = cur.fetchone()
    conn.close()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    return templates.TemplateResponse(
        request,
        "patient_edit.html",
        {"user": user, "patient": patient},
    )


@app.post("/patients/{patient_id}/edit")
def edit_patient_submit(
    request: Request,
    patient_id: int,
    full_name: str = Form(...),
    date_of_birth: str = Form(...),
    contact_info: str = Form(...),
    address: str = Form(...),
):
    require_roles(request, ["receptionist", "admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE patients SET full_name = ?, date_of_birth = ?, contact_info = ?, address = ? WHERE id = ?",
        (full_name.strip(), date_of_birth, contact_info.strip(), address.strip(), patient_id),
    )
    conn.commit()
    conn.close()
    return RedirectResponse(url="/patients", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/patients/{patient_id}/deactivate")
def deactivate_patient(request: Request, patient_id: int):
    require_roles(request, ["receptionist", "admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE patients SET is_active = 0 WHERE id = ?", (patient_id,))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/patients", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/doctors", response_class=HTMLResponse)
def list_doctors(request: Request, specialization: str = "", only_available: Optional[str] = None):
    user = require_roles(request, ["admin"])
    conn = get_connection()
    cur = conn.cursor()
    sql = "SELECT * FROM doctors WHERE 1=1"
    params = []
    if specialization.strip():
        sql += " AND specialization LIKE ?"
        params.append(f"%{specialization.strip()}%")
    if only_available == "1":
        sql += " AND is_available = 1 AND is_active = 1"
    sql += " ORDER BY id DESC"
    cur.execute(sql, params)
    doctors = cur.fetchall()
    conn.close()
    return templates.TemplateResponse(
        request,
        "doctors.html",
        {
            "user": user,
            "doctors": doctors,
            "specialization": specialization,
            "only_available": only_available == "1",
        },
    )


@app.post("/doctors/create")
def create_doctor(
    request: Request,
    full_name: str = Form(...),
    contact_info: str = Form(...),
    specialization: str = Form(...),
    is_available: int = Form(1),
):
    require_roles(request, ["admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO doctors (full_name, contact_info, specialization, is_available, is_active) VALUES (?, ?, ?, ?, 1)",
        (full_name.strip(), contact_info.strip(), specialization.strip(), is_available),
    )
    conn.commit()
    conn.close()
    return RedirectResponse(url="/doctors", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/doctors/{doctor_id}/update")
def update_doctor(
    request: Request,
    doctor_id: int,
    contact_info: str = Form(...),
    specialization: str = Form(...),
    is_available: int = Form(...),
):
    require_roles(request, ["admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "UPDATE doctors SET contact_info = ?, specialization = ?, is_available = ? WHERE id = ?",
        (contact_info.strip(), specialization.strip(), is_available, doctor_id),
    )
    conn.commit()
    conn.close()
    return RedirectResponse(url="/doctors", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/doctors/{doctor_id}/deactivate")
def deactivate_doctor(request: Request, doctor_id: int):
    require_roles(request, ["admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE doctors SET is_active = 0, is_available = 0 WHERE id = ?", (doctor_id,))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/doctors", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/users", response_class=HTMLResponse)
def list_users(request: Request):
    user = require_roles(request, ["admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, username, full_name, role, doctor_id FROM users ORDER BY id ASC")
    users = cur.fetchall()
    cur.execute("SELECT id, full_name, specialization FROM doctors WHERE is_active = 1")
    doctors = cur.fetchall()
    conn.close()
    return templates.TemplateResponse(
        request,
        "users.html",
        {"user": user, "users": users, "doctors": doctors},
    )


@app.post("/users/create")
def create_user(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    full_name: str = Form(...),
    role: str = Form(...),
    doctor_id: str = Form(""),
):
    require_roles(request, ["admin"])
    linked_doctor_id = int(doctor_id) if doctor_id.strip() else None
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO users (username, password_hash, role, full_name, doctor_id) VALUES (?, ?, ?, ?, ?)",
        (username.strip(), hash_password(password), role, full_name.strip(), linked_doctor_id),
    )
    conn.commit()
    conn.close()
    return RedirectResponse(url="/users", status_code=status.HTTP_303_SEE_OTHER)


def _render_appointments(request: Request, user: dict, error: str = None, status_code: int = 200):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM patients WHERE is_active = 1 ORDER BY full_name ASC")
    patients = cur.fetchall()
    cur.execute("SELECT * FROM doctors WHERE is_active = 1 AND is_available = 1 ORDER BY full_name ASC")
    doctors = cur.fetchall()
    cur.execute("""
        SELECT a.*, p.full_name AS patient_name, d.full_name AS doctor_name, d.specialization
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        ORDER BY a.appointment_date DESC, a.appointment_time DESC
    """)
    appointments = cur.fetchall()
    conn.close()
    return templates.TemplateResponse(
        request,
        "appointments.html",
        {
            "user": user,
            "patients": patients,
            "doctors": doctors,
            "appointments": appointments,
            "error": error,
        },
        status_code=status_code,
    )


@app.get("/appointments", response_class=HTMLResponse)
def list_appointments(request: Request):
    user = require_roles(request, ["receptionist", "admin"])
    return _render_appointments(request, user)


@app.post("/appointments/create", response_class=HTMLResponse)
def create_appointment(
    request: Request,
    patient_id: int = Form(...),
    doctor_id: int = Form(...),
    appointment_date: str = Form(...),
    appointment_time: str = Form(...),
    reason: str = Form(...),
):
    user = require_roles(request, ["receptionist", "admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT COUNT(*) FROM appointments
        WHERE doctor_id = ? AND appointment_date = ? AND appointment_time = ? AND status != 'cancelled'
        """,
        (doctor_id, appointment_date, appointment_time),
    )
    conflict_count = cur.fetchone()[0]
    if conflict_count > 0:
        conn.close()
        return _render_appointments(
            request,
            user,
            error="Scheduling conflict: This doctor already has an appointment at that exact date and time.",
            status_code=status.HTTP_409_CONFLICT,
        )

    cur.execute(
        """
        INSERT INTO appointments (patient_id, doctor_id, appointment_date, appointment_time, reason, status)
        VALUES (?, ?, ?, ?, ?, 'scheduled')
        """,
        (patient_id, doctor_id, appointment_date, appointment_time, reason.strip()),
    )
    conn.commit()
    conn.close()
    return RedirectResponse(url="/appointments", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/appointments/{appointment_id}/status")
def update_appointment_status(request: Request, appointment_id: int, status_val: str = Form(..., alias="status")):
    require_roles(request, ["receptionist", "admin"])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE appointments SET status = ? WHERE id = ?", (status_val, appointment_id))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/appointments", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/doctor/workspace", response_class=HTMLResponse)
def doctor_workspace(request: Request):
    user = require_roles(request, ["doctor"])
    doctor_id = user.get("doctor_id")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT a.*, p.full_name AS patient_name, p.date_of_birth
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        WHERE a.doctor_id = ?
        ORDER BY a.appointment_date DESC, a.appointment_time DESC
        """,
        (doctor_id,),
    )
    appointments = cur.fetchall()

    cur.execute(
        """
        SELECT DISTINCT p.id, p.full_name
        FROM patients p
        JOIN appointments a ON a.patient_id = p.id
        WHERE a.doctor_id = ?
        """,
        (doctor_id,),
    )
    patients = cur.fetchall()

    cur.execute(
        """
        SELECT mr.*, p.full_name AS patient_name, d.full_name AS doctor_name
        FROM medical_records mr
        JOIN patients p ON mr.patient_id = p.id
        JOIN doctors d ON mr.doctor_id = d.id
        WHERE mr.doctor_id = ?
        ORDER BY mr.visit_date DESC, mr.id DESC
        """,
        (doctor_id,),
    )
    records = cur.fetchall()
    conn.close()

    return templates.TemplateResponse(
        request,
        "doctor_workspace.html",
        {
            "user": user,
            "appointments": appointments,
            "patients": patients,
            "records": records,
        },
    )


@app.post("/doctor/records/create")
def create_medical_record(
    request: Request,
    patient_id: int = Form(...),
    appointment_id: str = Form(""),
    visit_date: str = Form(...),
    diagnosis: str = Form(...),
    notes: str = Form(...),
):
    user = require_roles(request, ["doctor"])
    doctor_id = user.get("doctor_id")
    appt_id = int(appointment_id) if appointment_id.strip() else None

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO medical_records (appointment_id, patient_id, doctor_id, visit_date, diagnosis, notes)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (appt_id, patient_id, doctor_id, visit_date, diagnosis.strip(), notes.strip()),
    )
    if appt_id:
        cur.execute("UPDATE appointments SET status = 'completed' WHERE id = ?", (appt_id,))
    conn.commit()
    conn.close()
    return RedirectResponse(url="/doctor/workspace", status_code=status.HTTP_303_SEE_OTHER)


@app.get("/doctor/export-csv")
def export_medical_records_csv(request: Request):
    user = require_roles(request, ["doctor"])
    doctor_id = user.get("doctor_id")
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """
        SELECT mr.id, mr.visit_date, p.full_name AS patient_name, p.date_of_birth,
               d.full_name AS doctor_name, mr.diagnosis, mr.notes
        FROM medical_records mr
        JOIN patients p ON mr.patient_id = p.id
        JOIN doctors d ON mr.doctor_id = d.id
        WHERE mr.doctor_id = ?
        ORDER BY mr.visit_date DESC, mr.id DESC
        """,
        (doctor_id,),
    )
    rows = cur.fetchall()
    conn.close()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Record ID", "Visit Date", "Patient Name", "Date of Birth", "Doctor", "Diagnosis", "Notes"])
    for row in rows:
        writer.writerow([
            row["id"],
            row["visit_date"],
            row["patient_name"],
            row["date_of_birth"],
            row["doctor_name"],
            row["diagnosis"],
            row["notes"],
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=medical_records_report.csv"},
    )
