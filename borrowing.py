
import sqlite3
from datetime import date, timedelta

from database import get_connection


RESERVATION_HOURS = 24


# ======================================
# RESERVATION QUEUE HELPERS
# ======================================

def _promote_next_waiting(conn, book_id):
    """
    Assign an available physical copy to the oldest
    waiting reservation.
    """

    cursor = conn.cursor()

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
        return False

    cursor.execute("""
        SELECT reservation_id
        FROM reservations
        WHERE book_id = ?
          AND status = 'Waiting'
        ORDER BY queue_time, reservation_id
        LIMIT 1
    """, (book_id,))

    reservation = cursor.fetchone()

    if not reservation:
        return False

    copy_id = copy[0]
    reservation_id = reservation[0]

    cursor.execute("""
        UPDATE book_copies
        SET status = 'Reserved'
        WHERE copy_id = ?
          AND status = 'Available'
    """, (copy_id,))

    if cursor.rowcount != 1:
        return False

    cursor.execute("""
        UPDATE reservations
        SET status = 'Ready',
            copy_id = ?,
            expiry = datetime('now', '+24 hours')
        WHERE reservation_id = ?
          AND status = 'Waiting'
    """, (copy_id, reservation_id))

    if cursor.rowcount != 1:
        cursor.execute("""
            UPDATE book_copies
            SET status = 'Available'
            WHERE copy_id = ?
              AND status = 'Reserved'
        """, (copy_id,))
        return False

    return True


def _process_expired(conn, book_id=None):
    """
    Expire overdue reservations and make their copies
    available for the next students in the queue.
    """

    cursor = conn.cursor()

    if book_id is None:
        cursor.execute("""
            SELECT reservation_id, book_id, copy_id
            FROM reservations
            WHERE status = 'Ready'
              AND expiry IS NOT NULL
              AND datetime(expiry) <= datetime('now')
        """)
    else:
        cursor.execute("""
            SELECT reservation_id, book_id, copy_id
            FROM reservations
            WHERE status = 'Ready'
              AND book_id = ?
              AND expiry IS NOT NULL
              AND datetime(expiry) <= datetime('now')
        """, (book_id,))

    expired_records = cursor.fetchall()
    affected_books = set()

    for reservation_id, current_book_id, copy_id in expired_records:

        cursor.execute("""
            UPDATE reservations
            SET status = 'Expired'
            WHERE reservation_id = ?
              AND status = 'Ready'
        """, (reservation_id,))

        if cursor.rowcount == 1:
            affected_books.add(current_book_id)

            if copy_id is not None:
                cursor.execute("""
                    UPDATE book_copies
                    SET status = 'Available'
                    WHERE copy_id = ?
                      AND status = 'Reserved'
                """, (copy_id,))

    for current_book_id in affected_books:
        while _promote_next_waiting(conn, current_book_id):
            pass


def process_reservation_expiries():
    """Process expired reservations."""

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn)
        conn.commit()
        return True

    except sqlite3.Error:
        conn.rollback()
        return False

    finally:
        conn.close()


# ======================================
# RESERVE A BOOK
# ======================================

def reserve_book(student_id, book_id):
    """
    Add a student to the waiting queue when no
    physical copies are available.
    """

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn, book_id)

        cursor = conn.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM book_copies
            WHERE book_id = ?
              AND status = 'Available'
        """, (book_id,))

        available = cursor.fetchone()[0]

        if available > 0:
            conn.rollback()
            return False, "A copy is available. Please borrow it directly."

        cursor.execute("""
            SELECT COUNT(*)
            FROM borrowings b
            JOIN book_copies c
                ON b.copy_id = c.copy_id
            WHERE b.student_id = ?
              AND c.book_id = ?
              AND b.status = 'Borrowed'
        """, (student_id, book_id))

        if cursor.fetchone()[0] > 0:
            conn.rollback()
            return False, "You have already borrowed this book."

        cursor.execute("""
            SELECT reservation_id, status
            FROM reservations
            WHERE student_id = ?
              AND book_id = ?
              AND status IN ('Waiting', 'Ready')
        """, (student_id, book_id))

        existing = cursor.fetchone()

        if existing:
            conn.rollback()
            return False, (
                f"You already have an active reservation "
                f"(status: {existing[1]})."
            )

        cursor.execute("""
            INSERT INTO reservations
                (student_id, book_id, status)
            VALUES (?, ?, 'Waiting')
        """, (student_id, book_id))

        reservation_id = cursor.lastrowid

        cursor.execute("""
            SELECT COUNT(*)
            FROM reservations
            WHERE book_id = ?
              AND status = 'Waiting'
        """, (book_id,))

        position = cursor.fetchone()[0]

        conn.commit()

        return True, (
            f"Reservation successful! Your current waiting "
            f"queue position is {position}. "
            f"Reservation ID: {reservation_id}"
        )

    except sqlite3.IntegrityError:
        conn.rollback()
        return False, "You already have an active reservation."

    except sqlite3.Error as error:
        conn.rollback()
        return False, f"Reservation failed: {error}"

    finally:
        conn.close()


# ======================================
# STUDENT RESERVATION HISTORY
# ======================================

def get_student_reservations(student_id):

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn)

        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                r.reservation_id,
                b.title,
                b.author,
                r.queue_time,
                r.status,
                r.expiry,
                r.book_id
            FROM reservations r
            JOIN books b
                ON r.book_id = b.book_id
            WHERE r.student_id = ?
            ORDER BY r.reservation_id DESC
        """, (student_id,))

        records = cursor.fetchall()

        conn.commit()
        return records

    except sqlite3.Error:
        conn.rollback()
        return []

    finally:
        conn.close()


# ======================================
# CANCEL RESERVATION
# ======================================

def cancel_reservation(student_id, reservation_id):
    """Cancel a student's own active reservation."""

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn)

        cursor = conn.cursor()

        cursor.execute("""
            SELECT book_id, copy_id, status
            FROM reservations
            WHERE reservation_id = ?
              AND student_id = ?
              AND status IN ('Waiting', 'Ready')
        """, (reservation_id, student_id))

        reservation = cursor.fetchone()

        if not reservation:
            conn.rollback()
            return False, "Active reservation not found."

        book_id, copy_id, status = reservation

        cursor.execute("""
            UPDATE reservations
            SET status = 'Cancelled'
            WHERE reservation_id = ?
              AND student_id = ?
        """, (reservation_id, student_id))

        if cursor.rowcount != 1:
            conn.rollback()
            return False, "Unable to cancel this reservation."

        if status == 'Ready' and copy_id is not None:

            cursor.execute("""
                UPDATE book_copies
                SET status = 'Available'
                WHERE copy_id = ?
                  AND status = 'Reserved'
            """, (copy_id,))

            _promote_next_waiting(conn, book_id)

        conn.commit()

        return True, "Reservation cancelled successfully."

    except sqlite3.Error as error:
        conn.rollback()
        return False, f"Cancellation failed: {error}"

    finally:
        conn.close()


# ======================================
# COLLECT RESERVED BOOK
# ======================================

def borrow_reserved_book(student_id, reservation_id):
    """Collect a book assigned to a student's reservation."""

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn)

        cursor = conn.cursor()

        cursor.execute("""
            SELECT book_id, copy_id
            FROM reservations
            WHERE reservation_id = ?
              AND student_id = ?
              AND status = 'Ready'
              AND expiry IS NOT NULL
              AND datetime(expiry) > datetime('now')
        """, (reservation_id, student_id))

        reservation = cursor.fetchone()

        if not reservation or reservation[1] is None:
            conn.rollback()
            return False, "This reservation is no longer available."

        book_id, copy_id = reservation

        cursor.execute("""
            UPDATE book_copies
            SET status = 'Borrowed'
            WHERE copy_id = ?
              AND status = 'Reserved'
        """, (copy_id,))

        if cursor.rowcount != 1:
            conn.rollback()
            return False, "The reserved copy is no longer available."

        due_date = (date.today() + timedelta(days=14)).isoformat()

        cursor.execute("""
            INSERT INTO borrowings
                (student_id, copy_id, due_date, status)
            VALUES (?, ?, ?, 'Borrowed')
        """, (student_id, copy_id, due_date))

        cursor.execute("""
            UPDATE reservations
            SET status = 'Completed'
            WHERE reservation_id = ?
              AND student_id = ?
              AND status = 'Ready'
        """, (reservation_id, student_id))

        if cursor.rowcount != 1:
            conn.rollback()
            return False, "Unable to complete this reservation."

        conn.commit()

        return True, (
            f"Reserved book collected successfully! "
            f"Due date: {due_date}"
        )

    except sqlite3.Error as error:
        conn.rollback()
        return False, f"Collection failed: {error}"

    finally:
        conn.close()


# ======================================
# LIBRARIAN RESERVATION VIEW
# ======================================

def get_all_reservations():

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn)

        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                r.reservation_id,
                s.name,
                s.email,
                b.title,
                r.queue_time,
                r.status,
                r.expiry
            FROM reservations r
            JOIN students s
                ON r.student_id = s.student_id
            JOIN books b
                ON r.book_id = b.book_id
            ORDER BY
                CASE r.status
                    WHEN 'Ready' THEN 1
                    WHEN 'Waiting' THEN 2
                    ELSE 3
                END,
                r.queue_time,
                r.reservation_id
        """)

        records = cursor.fetchall()

        conn.commit()
        return records

    except sqlite3.Error:
        conn.rollback()
        return []

    finally:
        conn.close()


# ======================================
# BORROW A NORMAL AVAILABLE BOOK
# ======================================

def borrow_book(student_id, book_id):

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn, book_id)

        cursor = conn.cursor()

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
            return False, (
                "Sorry, no copies are currently available. "
                "You can reserve this book."
            )

        copy_id = copy[0]

        cursor.execute("""
            UPDATE book_copies
            SET status = 'Borrowed'
            WHERE copy_id = ?
              AND status = 'Available'
        """, (copy_id,))

        if cursor.rowcount != 1:
            conn.rollback()
            return False, "This copy is no longer available."

        due_date = (date.today() + timedelta(days=14)).isoformat()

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


# ======================================
# STUDENT BORROWING HISTORY
# ======================================

def get_student_borrowings(student_id):

    conn = get_connection()
    cursor = conn.cursor()

    try:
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

        return cursor.fetchall()

    finally:
        conn.close()


# ======================================
# RETURN BOOK
# ======================================

def return_book(borrowing_id):
    """
    Return a borrowed book.
    Automatically assign the returned copy
    to the oldest waiting reservation.
    """

    conn = get_connection()

    try:
        conn.execute("BEGIN IMMEDIATE")
        _process_expired(conn)

        cursor = conn.cursor()

        cursor.execute("""
            SELECT c.copy_id, c.book_id
            FROM borrowings b
            JOIN book_copies c
                ON b.copy_id = c.copy_id
            WHERE b.borrowing_id = ?
              AND b.status = 'Borrowed'
        """, (borrowing_id,))

        result = cursor.fetchone()

        if not result:
            conn.rollback()
            return False

        copy_id, book_id = result

        cursor.execute("""
            UPDATE borrowings
            SET status = 'Returned',
                return_date = CURRENT_TIMESTAMP
            WHERE borrowing_id = ?
              AND status = 'Borrowed'
        """, (borrowing_id,))

        if cursor.rowcount != 1:
            conn.rollback()
            return False

        cursor.execute("""
            UPDATE book_copies
            SET status = 'Available'
            WHERE copy_id = ?
              AND status = 'Borrowed'
        """, (copy_id,))

        if cursor.rowcount != 1:
            conn.rollback()
            return False

        # Give the returned copy to the next student in the queue.
        _promote_next_waiting(conn, book_id)

        conn.commit()
        return True

    except sqlite3.Error:
        conn.rollback()
        return False

    finally:
        conn.close()
