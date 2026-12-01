
import sqlite3


def recommend_books(student_topics):

    conn = sqlite3.connect("studysphere.db")
    cursor = conn.cursor()

    cursor.execute("""
        SELECT
            books.book_id,
            books.title,
            books.author,
            books.topics,
            books.level,
            COUNT(
                CASE WHEN book_copies.status = 'Available'
                THEN 1 END
            )
        FROM books
        LEFT JOIN book_copies
        ON books.book_id = book_copies.book_id
        GROUP BY books.book_id
    """)

    books = cursor.fetchall()
    conn.close()

    results = []

    requested_topics = {
        topic.strip().lower()
        for topic in student_topics.split(",")
        if topic.strip()
    }

    for book in books:

        book_id, title, author, topics, level, available = book

        book_topics = {
            topic.strip().lower()
            for topic in topics.split(",")
        }

        matched = requested_topics.intersection(book_topics)

        if requested_topics:
            score = len(matched) / len(requested_topics) * 100
        else:
            score = 0

        if score > 0:

            results.append({
                "title": title,
                "author": author,
                "score": round(score, 1),
                "matched": list(matched),
                "available": available,
                "level": level
            })

    results.sort(
        key=lambda x: (x["score"], x["available"]),
        reverse=True
    )

    return results


# Intelligent Alternative Finder
def find_alternatives(student_topics, unavailable_book_title):

    results = recommend_books(student_topics)

    alternatives = []

    for book in results:

        if (
            book["title"] != unavailable_book_title
            and book["available"] > 0
        ):
            alternatives.append(book)

    return alternatives
