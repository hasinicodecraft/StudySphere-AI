
import sqlite3

DB_NAME = "studysphere.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME, timeout=30)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    return conn


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS books (
            book_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT,
            topics TEXT,
            level TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS book_copies (
            copy_id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL,
            status TEXT DEFAULT 'Available',
            FOREIGN KEY (book_id) REFERENCES books(book_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS missions (
            mission_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            goal TEXT,
            deadline TEXT,
            topics TEXT,
            FOREIGN KEY (student_id) REFERENCES students(student_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS study_tasks (
            task_id INTEGER PRIMARY KEY AUTOINCREMENT,
            mission_id INTEGER,
            topic TEXT,
            day INTEGER,
            status TEXT DEFAULT 'Not Started',
            FOREIGN KEY (mission_id) REFERENCES missions(mission_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reservations (
            reservation_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER,
            book_id INTEGER,
            queue_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            status TEXT DEFAULT 'Waiting',
            expiry TEXT,
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (book_id) REFERENCES books(book_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS borrowings (
            borrowing_id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            copy_id INTEGER NOT NULL,
            borrow_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            due_date TEXT NOT NULL,
            return_date TEXT,
            status TEXT DEFAULT 'Borrowed',
            FOREIGN KEY (student_id) REFERENCES students(student_id),
            FOREIGN KEY (copy_id) REFERENCES book_copies(copy_id)
        )
    """)

    # Safely migrate an existing reservations table.
    reservation_columns = {
        row[1] for row in cursor.execute(
            "PRAGMA table_info(reservations)"
        ).fetchall()
    }

    if "copy_id" not in reservation_columns:
        cursor.execute("""
            ALTER TABLE reservations
            ADD COLUMN copy_id INTEGER
        """)

    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_reservation_queue
        ON reservations(book_id, status, queue_time, reservation_id)
    """)

    # Prevent duplicate active reservations by the same student.
    cursor.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS idx_one_active_reservation
        ON reservations(student_id, book_id)
        WHERE status IN ('Waiting', 'Ready')
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_tables()
    print("StudySphere AI database created successfully!")
