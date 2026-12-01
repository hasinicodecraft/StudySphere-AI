
import sqlite3

conn = sqlite3.connect("studysphere.db")
cursor = conn.cursor()

books = [
    (
        "Artificial Intelligence: A Modern Approach",
        "Stuart Russell and Peter Norvig",
        "Search Algorithms, Knowledge Representation, Machine Learning",
        "Advanced",
        2
    ),
    (
        "Introduction to Machine Learning",
        "Ethem Alpaydin",
        "Machine Learning, KNN, Bayesian Learning",
        "Intermediate",
        3
    ),
    (
        "Pattern Recognition and Machine Learning",
        "Christopher Bishop",
        "Bayesian Learning, Classification, Probability",
        "Advanced",
        1
    ),
    (
        "Python Programming",
        "John Zelle",
        "Python, Programming, Basics",
        "Beginner",
        4
    ),
    (
        "Data Structures and Algorithms",
        "Narasimha Karumanchi",
        "Algorithms, Searching, Sorting, Data Structures",
        "Intermediate",
        3
    )
]

for title, author, topics, level, copies in books:

    cursor.execute("""
        INSERT INTO books (title, author, topics, level)
        VALUES (?, ?, ?, ?)
    """, (title, author, topics, level))

    book_id = cursor.lastrowid

    for i in range(copies):
        cursor.execute("""
            INSERT INTO book_copies (book_id, status)
            VALUES (?, 'Available')
        """, (book_id,))

conn.commit()
conn.close()

print("Sample books added successfully!")
