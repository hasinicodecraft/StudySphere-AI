
import sqlite3
from datetime import date, timedelta

from database import get_connection


def borrow_book(student_id, book_id):
    conn = get_connection()

    try:
        # Start a transaction to prevent two students
        # from borrowing the same available copy.
        conn.execute("BEGIN IMMEDIATE")

        cursor = conn.cursor()

        # Find one available physical copy.
        cursor.execute("""
            SELECT copy_id
            FROM book_copies
            WHERE book_id = ?
              AND status = 'Available'
            ORDER BY copy_id
            LIMIT 1
        """, (book_id,))

        copy = cursor.fetchone()

        if not copy:
            conn.rollback()
            return False, "Sorry, no copies are currently available."

        copy_id = copy[0]

        # Mark the selected copy as borrowed.
        cursor.execute("""
            UPDATE book_copies
            SET status = 'Borrowed'
            WHERE copy_id = ?
              AND status = 'Available'
        """, (copy_id,))

        if cursor.rowcount != 1:
            conn.rollback()
            return False, "This copy is no longer available."

        # Set a borrowing period of 14 days.
        due_date = (date.today() + timedelta(days=14)).isoformat()

        # Save the borrowing record.
        cursor.execute("""
            INSERT INTO borrowings
            (student_id, copy_id, due_date, status)
            VALUES (?, ?, ?, 'Borrowed')
        """, (student_id, copy_id, due_date))

        conn.commit()

        return True, f"Book borrowed successfully! Due date: {due_date}"

    except sqlite3.Error as error:
        conn.rollback()
        return False, f"Borrowing failed: {error}"

    finally:
        conn.close()


def get_student_borrowings(student_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            borrowings.borrowing_id,
            books.title,
            books.author,
            borrowings.borrow_date,
            borrowings.due_date,
            borrowings.status
        FROM borrowings
        JOIN book_copies
            ON borrowings.copy_id = book_copies.copy_id
        JOIN books
            ON book_copies.book_id = books.book_id
        WHERE borrowings.student_id = ?
        ORDER BY borrowings.borrowing_id DESC
    """, (student_id,))

    records = cursor.fetchall()
    conn.close()

    return records

def return_book(borrowing_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT copy_id
        FROM borrowings
        WHERE borrowing_id = ? AND status = 'Borrowed'
    """, (borrowing_id,))

    result = cursor.fetchone()

    if not result:
        conn.close()
        return False

    copy_id = result[0]

    cursor.execute("""
        UPDATE borrowings
        SET status = 'Returned',
            return_date = CURRENT_TIMESTAMP
        WHERE borrowing_id = ?
    """, (borrowing_id,))

    cursor.execute("""
        UPDATE book_copies
        SET status = 'Available'
        WHERE copy_id = ?
    """, (copy_id,))

    conn.commit()
    conn.close()
    return True
