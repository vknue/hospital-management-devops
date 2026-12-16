import os
import sqlite3
import bcrypt

DB_PATH = os.getenv("DATABASE_PATH", "hospital.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), hashed_password.encode("utf-8"))


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('admin', 'receptionist', 'doctor')),
            full_name TEXT NOT NULL,
            doctor_id INTEGER
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            date_of_birth TEXT NOT NULL,
            contact_info TEXT NOT NULL,
            address TEXT NOT NULL,
            is_active INTEGER NOT NULL DEFAULT 1
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            contact_info TEXT NOT NULL,
            specialization TEXT NOT NULL,
            is_available INTEGER NOT NULL DEFAULT 1,
            is_active INTEGER NOT NULL DEFAULT 1
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            appointment_date TEXT NOT NULL,
            appointment_time TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'scheduled' CHECK(status IN ('scheduled', 'completed', 'cancelled')),
            FOREIGN KEY(patient_id) REFERENCES patients(id),
            FOREIGN KEY(doctor_id) REFERENCES doctors(id)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS medical_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            appointment_id INTEGER,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            visit_date TEXT NOT NULL,
            diagnosis TEXT NOT NULL,
            notes TEXT NOT NULL,
            FOREIGN KEY(appointment_id) REFERENCES appointments(id),
            FOREIGN KEY(patient_id) REFERENCES patients(id),
            FOREIGN KEY(doctor_id) REFERENCES doctors(id)
        )
    """)

    cur.execute("SELECT COUNT(*) FROM doctors")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO doctors (full_name, contact_info, specialization, is_available, is_active) VALUES (?, ?, ?, 1, 1)",
            ("Dr. Ana Horvat", "+385 91 555 0101", "Cardiology"),
        )
        doctor_one_id = cur.lastrowid
        cur.execute(
            "INSERT INTO doctors (full_name, contact_info, specialization, is_available, is_active) VALUES (?, ?, ?, 1, 1)",
            ("Dr. Marko Kovac", "+385 91 555 0102", "Neurology"),
        )
    else:
        cur.execute("SELECT id FROM doctors ORDER BY id ASC LIMIT 1")
        doctor_one_id = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        seed_users = [
            ("admin", hash_password("admin123"), "admin", "System Administrator", None),
            ("reception", hash_password("recep123"), "receptionist", "Ivana Novak", None),
            ("doctor", hash_password("doc123"), "doctor", "Dr. Ana Horvat", doctor_one_id),
        ]
        cur.executemany(
            "INSERT INTO users (username, password_hash, role, full_name, doctor_id) VALUES (?, ?, ?, ?, ?)",
            seed_users,
        )

    cur.execute("SELECT COUNT(*) FROM patients")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO patients (full_name, date_of_birth, contact_info, address, is_active) VALUES (?, ?, ?, ?, 1)",
            ("Petar Maric", "1988-04-12", "+385 98 111 2233", "Obala kralja Tomislava 5, Zadar"),
        )

    conn.commit()
    conn.close()