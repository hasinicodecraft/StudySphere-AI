
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

from database import get_connection


def create_users_table():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
                CHECK(role IN ('student', 'librarian', 'admin')),
            department TEXT,
            academic_year TEXT,
            student_id INTEGER UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active INTEGER DEFAULT 1,
            FOREIGN KEY (student_id) REFERENCES students(student_id)
        )
    """)

    conn.commit()
    conn.close()


def register_student(full_name, email, password, department, academic_year):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        password_hash = generate_password_hash(password)

        cursor.execute(
            "INSERT INTO students (name, email) VALUES (?, ?)",
            (full_name, email)
        )

        student_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO users
            (full_name, email, password_hash, role,
             department, academic_year, student_id)
            VALUES (?, ?, ?, 'student', ?, ?, ?)
        """, (
            full_name,
            email,
            password_hash,
            department,
            academic_year,
            student_id
        ))

        conn.commit()
        return True, "Registration successful!"

    except sqlite3.IntegrityError:
        conn.rollback()
        return False, "This email is already registered."

    finally:
        conn.close()


def authenticate_user(email, password):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT user_id, full_name, email, password_hash, role,
               department, academic_year, student_id
        FROM users
        WHERE email = ? AND is_active = 1
    """, (email,))

    user = cursor.fetchone()
    conn.close()

    if user and check_password_hash(user[3], password):
        return {
            "user_id": user[0],
            "full_name": user[1],
            "email": user[2],
            "role": user[4],
            "department": user[5],
            "academic_year": user[6],
            "student_id": user[7]
        }

    return None
