
import sqlite3

DB_NAME = "studysphere.db"


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def create_tables():
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Students
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            student_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE
        )
    """)

    # 2. Books
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS books (
            book_id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT,
            topics TEXT,
            level TEXT
        )
    """)

    # 3. Individual book copies
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS book_copies (
            copy_id INTEGER PRIMARY KEY AUTOINCREMENT,
            book_id INTEGER NOT NULL,
            status TEXT DEFAULT 'Available',
            FOREIGN KEY (book_id) REFERENCES books(book_id)
        )
    """)

    # 4. Student study missions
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

    # 5. Daily study tasks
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

    # 6. Reservations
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

    # 7. Book borrowing records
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

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_tables()
    print("StudySphere AI database created successfully!")
