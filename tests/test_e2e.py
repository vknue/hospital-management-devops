import os
import socket
import subprocess
import sys
import time
import urllib.request
import pytest
from playwright.sync_api import Page, expect


def _get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    port = _get_free_port()
    db_path = tmp_path_factory.mktemp("e2e_data") / "e2e_hospital.db"
    env = os.environ.copy()
    env["DATABASE_PATH"] = str(db_path)

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/health") as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.3)
    else:
        proc.terminate()
        raise RuntimeError("Live server failed to start within 15 seconds")

    yield base_url

    proc.terminate()
    proc.wait(timeout=5)


def test_e2e_full_hospital_workflow(page: Page, live_server: str):
    page.goto(f"{live_server}/login")
    page.fill("#username", "reception")
    page.fill("#password", "recep123")
    page.click("#login-submit")
    expect(page).to_have_url(f"{live_server}/dashboard")

    page.click("a[href='/patients']")
    page.fill("input[name='full_name']", "Elena Jurisic")
    page.fill("input[name='date_of_birth']", "1995-03-18")
    page.fill("input[name='contact_info']", "+385 91 777 8899")
    page.fill("input[name='address']", "Ilica 45, Zagreb")
    page.click("#create-patient-btn")
    expect(page.locator("body")).to_contain_text("Elena Jurisic")

    page.click("a[href='/appointments']")
    page.select_option("#patient_id", label="Elena Jurisic (DOB: 1995-03-18)")
    page.select_option("#doctor_id", value="1")
    page.fill("#appointment_date", "2026-12-28")
    page.fill("#appointment_time", "09:30")
    page.fill("#reason", "Cardiology Consultation")
    page.click("#schedule-btn")
    expect(page.locator("body")).to_contain_text("Cardiology Consultation")

    page.select_option("#patient_id", label="Elena Jurisic (DOB: 1995-03-18)")
    page.select_option("#doctor_id", value="1")
    page.fill("#appointment_date", "2026-12-28")
    page.fill("#appointment_time", "09:30")
    page.fill("#reason", "Overlapping Consultation")
    page.click("#schedule-btn")
    expect(page.locator("#error-banner")).to_contain_text("Scheduling conflict")

    page.click("a[href='/logout']")
    page.fill("#username", "doctor")
    page.fill("#password", "doc123")
    page.click("#login-submit")
    page.click("a[href='/doctor/workspace']")
    expect(page.locator("body")).to_contain_text("Elena Jurisic")

    page.select_option("#record_patient_id", label="Elena Jurisic")
    page.fill("#visit_date", "2026-12-28")
    page.fill("#diagnosis", "Normal Sinus Rhythm")
    page.fill("#notes", "ECG normal, no further intervention needed.")
    page.click("#save-record-btn")
    expect(page.locator("body")).to_contain_text("Normal Sinus Rhythm")

    with page.expect_download() as download_info:
        page.click("#export-csv-btn")
    download = download_info.value
    assert download.suggested_filename == "medical_records_report.csv"
