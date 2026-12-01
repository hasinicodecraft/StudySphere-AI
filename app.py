
import streamlit as st
import textwrap

from database import create_tables, get_connection
from borrowing import (
    borrow_book,
    get_student_borrowings,
    return_book,
    reserve_book,
    get_student_reservations,
    cancel_reservation,
    borrow_reserved_book,
    get_all_reservations,
    process_reservation_expiries
)
from recommendation import recommend_books, find_alternatives
from auth import (
    create_users_table,
    register_student,
    authenticate_user
)


# ======================================
# PAGE CONFIGURATION
# ======================================

st.set_page_config(
    page_title="StudySphere AI",
    page_icon="📘",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# ======================================
# DATABASE INITIALIZATION
# ======================================

def initialize_database():
    create_tables()

    conn = get_connection()
    cursor = conn.cursor()

    book_count = cursor.execute(
        "SELECT COUNT(*) FROM books"
    ).fetchone()[0]

    if book_count == 0:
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

            for _ in range(copies):
                cursor.execute("""
                    INSERT INTO book_copies (book_id, status)
                    VALUES (?, 'Available')
                """, (book_id,))

    conn.commit()
    conn.close()

    process_reservation_expiries()


initialize_database()
create_users_table()


# ======================================
# SESSION STATE
# ======================================

if "user" not in st.session_state:
    st.session_state.user = None

if "book_results" not in st.session_state:
    st.session_state.book_results = None

if "book_search_query" not in st.session_state:
    st.session_state.book_search_query = ""


# ======================================
# HTML HELPER
# ======================================

def render_html(content):
    st.html(textwrap.dedent(content).strip())


# ======================================
# CUSTOM CSS
# ======================================

st.markdown("""
<style>
.stApp {
    background-color: #0B1220;
    color: #F8FAFC;
}

header[data-testid="stHeader"] {
    background-color: #0B1220;
}

#MainMenu, footer {
    visibility: hidden;
}

.main .block-container {
    max-width: 1250px;
    padding: 2rem 2rem 3rem 2rem;
}

h1, h2, h3, p, label {
    color: #F8FAFC;
}

.brand {
    font-size: 25px;
    font-weight: 800;
    color: white;
}

.brand span {
    color: #28B9EF;
}

.hero {
    padding: 35px 10px;
}

.hero-tag {
    color: #38BDF8;
    background: #101E32;
    border: 1px solid #1E4565;
    border-radius: 20px;
    padding: 7px 14px;
    display: inline-block;
    font-size: 12px;
}

.hero-title {
    font-size: 42px;
    font-weight: 800;
    line-height: 1.2;
    color: white;
}

.hero-title span {
    color: #28B9EF;
}

.muted {
    color: #94A3B8;
}

div[data-testid="stForm"] {
    background: #111D31;
    border: 1px solid #263B56;
    border-radius: 14px;
    padding: 25px;
}

.stTextInput label,
.stTextArea label,
.stSelectbox label,
.stNumberInput label {
    color: #DCE7F5 !important;
}

.stTextInput input,
.stTextArea textarea,
.stNumberInput input {
    background: #0B1424 !important;
    color: white !important;
    border: 1px solid #293B55 !important;
    border-radius: 7px !important;
}

div[data-testid="stSelectbox"] div[data-baseweb="select"] {
    background: #0B1424 !important;
    color: white !important;
}

div.stButton > button,
div[data-testid="stFormSubmitButton"] button {
    background: #29B9ED !important;
    color: #07111F !important;
    border: none !important;
    border-radius: 8px !important;
    min-height: 42px;
    font-weight: 700 !important;
}

div.stButton > button:hover,
div[data-testid="stFormSubmitButton"] button:hover {
    background: #60D0F7 !important;
}

div[data-testid="stMetric"] {
    background: #111D31;
    border: 1px solid #263B56;
    border-radius: 12px;
    padding: 18px;
}

div[data-testid="stMetric"] label {
    color: #94A3B8 !important;
}

div[data-testid="stMetricValue"] {
    color: #38BDF8 !important;
}

div[data-testid="stAlert"] {
    background: #142238 !important;
    border: 1px solid #28B9EF !important;
    border-radius: 10px !important;
}

div[data-testid="stAlert"] * {
    color: #FFFFFF !important;
    background: transparent !important;
}

.footer {
    text-align: center;
    color: #94A3B8;
    padding: 35px 0;
    font-size: 12px;
}

hr {
    border-color: #24344B;
}
</style>
""", unsafe_allow_html=True)


# ======================================
# STUDY PLAN GENERATOR
# ======================================

def generate_study_plan(topics, days):
    topic_list = [
        t.strip() for t in topics.split(",") if t.strip()
    ]

    plan = []
    base = len(topic_list) // days
    extra = len(topic_list) % days
    index = 0

    for day in range(1, days + 1):
        count = base + (1 if day <= extra else 0)
        daily_topics = topic_list[index:index + count]
        index += count

        if daily_topics:
            task = "Understand concepts and study examples"
        else:
            daily_topics = ["Revision and practice"]
            task = "Revise previous topics and solve questions"

        plan.append({
            "day": day,
            "topics": daily_topics,
            "task": task
        })

    return plan


# ======================================
# COMMON HELPERS
# ======================================

def show_brand():
    render_html("""
    <div class="brand">
        🌐 StudySphere <span>AI</span>
    </div>
    """)


def logout_button(key):
    if st.button("Logout", key=key):
        st.session_state.user = None
        st.session_state.book_results = None
        st.rerun()


def get_book_id(title):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT book_id FROM books WHERE title = ?",
        (title,)
    )

    result = cursor.fetchone()
    conn.close()

    return result[0] if result else None


def get_queue_count(book_id):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM reservations
        WHERE book_id = ? AND status = 'Waiting'
    """, (book_id,))

    count = cursor.fetchone()[0]
    conn.close()

    return count


# ======================================
# LOGIN AND REGISTRATION
# ======================================

def show_authentication():
    left, right = st.columns([1.1, 1], gap="large")

    with left:
        render_html("""
        <div class="hero">
            <div class="hero-tag">SMART ACADEMIC LIBRARY</div>
            <br><br>
            <div class="hero-title">
                Discover knowledge.<br>
                Explore resources.<br>
                <span>Learn smarter.</span>
            </div>
            <br>
            <p class="muted">
                StudySphere AI brings your academic library
                into one intelligent platform. Discover books,
                explore subjects and access learning resources.
            </p>
            <br>
            <h3>📚 Explore academic resources</h3>
            <p class="muted">Find books based on your subjects and interests.</p>
            <h3>🤖 Intelligent recommendations</h3>
            <p class="muted">Discover relevant books using topic matching.</p>
            <h3>🎓 Student-focused experience</h3>
            <p class="muted">Access your personal library and study planning tools.</p>
        </div>
        """)

    with right:
        st.markdown("<br><br>", unsafe_allow_html=True)
        st.markdown("## Welcome to StudySphere AI")

        page = st.radio(
            "Choose an option",
            ["Login", "Register"],
            horizontal=True,
            key="authentication_page"
        )

        if page == "Login":
            st.subheader("Sign in")

            with st.form("login_form"):
                email = st.text_input("Email address")
                password = st.text_input("Password", type="password")

                login_button = st.form_submit_button(
                    "Sign In",
                    use_container_width=True
                )

                if login_button:
                    if not email.strip() or not password:
                        st.error("Please enter your email and password.")
                    else:
                        user = authenticate_user(
                            email.strip().lower(),
                            password
                        )

                        if user:
                            st.session_state.user = user
                            st.rerun()
                        else:
                            st.error("Invalid email or password.")

            if st.button("Forgot Password?"):
                st.info("Password reset functionality will be added later.")

        else:
            st.subheader("Create your student account")

            with st.form("register_form"):
                full_name = st.text_input("Full name")
                email = st.text_input("Email address")
                department = st.text_input("Department")

                academic_year = st.selectbox(
                    "Academic year",
                    ["1st Year", "2nd Year", "3rd Year", "4th Year"]
                )

                password = st.text_input(
                    "Create password",
                    type="password"
                )

                confirm_password = st.text_input(
                    "Confirm password",
                    type="password"
                )

                register_button = st.form_submit_button(
                    "Create Account",
                    use_container_width=True
                )

                if register_button:
                    if not all([
                        full_name.strip(),
                        email.strip(),
                        department.strip(),
                        password,
                        confirm_password
                    ]):
                        st.error("Please fill in all fields.")
                    elif "@" not in email or "." not in email:
                        st.error("Please enter a valid email address.")
                    elif len(password) < 8:
                        st.error("Password must contain at least 8 characters.")
                    elif password != confirm_password:
                        st.error("Passwords do not match.")
                    else:
                        success, message = register_student(
                            full_name.strip(),
                            email.strip().lower(),
                            password,
                            department.strip(),
                            academic_year
                        )

                        if success:
                            st.success(message)
                            st.info("Please switch to Login.")
                        else:
                            st.error(message)


# ======================================
# STUDENT DASHBOARD
# ======================================

def student_dashboard(user):
    show_brand()
    logout_button("top_logout")

    st.divider()
    st.title(f"Welcome, {user['full_name']} 👋")
    st.caption("Your academic library and learning resources.")

    menu = st.radio(
        "Main Navigation",
        [
            "Dashboard",
            "Explore Books",
            "My Library",
            "AI Study Planner"
        ],
        horizontal=True,
        key="student_navigation"
    )

    st.divider()

    if menu == "Dashboard":
        st.subheader("Your Student Dashboard")

        col1, col2, col3 = st.columns(3)
        col1.metric("Account Type", "Student")
        col2.metric("Department", user["department"] or "Not set")
        col3.metric("Academic Year", user["academic_year"] or "Not set")

        st.markdown("### Explore your academic library")
        st.write(
            "Search academic books, discover resources "
            "and find materials relevant to your subjects."
        )

        st.info(
            "Explore Books to borrow available books or join "
            "the reservation queue when copies are unavailable."
        )

    # ----------------------------------
    # EXPLORE BOOKS
    # ----------------------------------

    elif menu == "Explore Books":
        st.subheader("Explore Academic Resources")

        with st.form("book_search_form"):
            search = st.text_input(
                "Search books by subject or topic",
                placeholder="Machine Learning, Python, Algorithms"
            )

            search_button = st.form_submit_button(
                "Find Books",
                use_container_width=True
            )

        if search_button:
            if not search.strip():
                st.warning("Please enter a topic.")
                st.session_state.book_results = None
            else:
                st.session_state.book_search_query = search.strip()
                st.session_state.book_results = recommend_books(
                    search.strip()
                )

        results = st.session_state.book_results

        if results is not None:
            if results:
                st.success(f"Found {len(results)} matching resources.")

                alternatives_dict = {}

                for book in results:
                    if book["available"] == 0:
                        alternatives = find_alternatives(
                            st.session_state.book_search_query,
                            book["title"]
                        )

                        for alt in alternatives:
                            alternatives_dict[alt["title"]] = alt

                alternative_titles = set(alternatives_dict.keys())

                for book in results:
                    if book["title"] in alternative_titles:
                        continue

                    with st.container(border=True):
                        st.markdown(f"### 📘 {book['title']}")
                        st.write("Author:", book["author"])

                        st.progress(
                            min(100, int(book["score"])) / 100
                        )

                        st.write(f"Topic match: {book['score']}%")
                        st.write(
                            "Matched topics:",
                            ", ".join(book["matched"])
                        )
                        st.write(
                            f"Available copies: {book['available']}"
                        )
                        st.write(f"Difficulty: {book['level']}")

                        book_id = get_book_id(book["title"])

                        if book["available"] > 0:
                            if st.button(
                                "📚 Borrow Book",
                                key=f"borrow_{book_id}"
                            ):
                                if not user["student_id"]:
                                    st.error("Your account has no student record.")
                                else:
                                    success, message = borrow_book(
                                        user["student_id"],
                                        book_id
                                    )

                                    if success:
                                        st.success(message)
                                        st.session_state.book_results = (
                                            recommend_books(
                                                st.session_state.book_search_query
                                            )
                                        )
                                        st.rerun()
                                    else:
                                        st.warning(message)

                        else:
                            st.warning("All copies are currently borrowed.")

                            if book_id and user["student_id"]:
                                waiting = get_queue_count(book_id)
                                st.caption(
                                    f"Students currently waiting: {waiting}"
                                )

                                if st.button(
                                    "⏳ Reserve This Book",
                                    key=f"reserve_{book_id}"
                                ):
                                    success, message = reserve_book(
                                        user["student_id"],
                                        book_id
                                    )

                                    if success:
                                        st.success(message)
                                        st.rerun()
                                    else:
                                        st.warning(message)

                if alternatives_dict:
                    st.markdown("### 📗 Alternative Resources")

                    for alt in alternatives_dict.values():
                        with st.container(border=True):
                            st.markdown(f"#### {alt['title']}")
                            st.write("Author:", alt["author"])
                            st.write(f"Topic match: {alt['score']}%")
                            st.write(
                                "Matched topics:",
                                ", ".join(alt["matched"])
                            )
                            st.write(
                                f"Available copies: {alt['available']}"
                            )

            else:
                st.info("No matching books found in the catalogue.")

    # ----------------------------------
    # MY LIBRARY
    # ----------------------------------

    elif menu == "My Library":
        st.subheader("My Library")

        student_id = user["student_id"]

        if not student_id:
            st.warning("Your account is not linked to a student record.")
        else:
            records = get_student_borrowings(student_id)

            borrowed_records = [
                record for record in records if record[5] == "Borrowed"
            ]

            returned_records = [
                record for record in records if record[5] == "Returned"
            ]

            col1, col2 = st.columns(2)
            col1.metric("Currently Borrowed", len(borrowed_records))
            col2.metric("Returned Books", len(returned_records))

            st.markdown("### 📖 Currently Borrowed Books")

            if borrowed_records:
                for record in borrowed_records:
                    borrowing_id, title, author, borrow_date, due_date, status = record

                    with st.container(border=True):
                        st.markdown(f"#### 📘 {title}")
                        st.write("Author:", author)
                        st.write("Borrowed on:", borrow_date)
                        st.write("Due date:", due_date)

                        if st.button(
                            "↩️ Return Book",
                            key=f"return_{borrowing_id}",
                            use_container_width=True
                        ):
                            if return_book(borrowing_id):
                                st.success(
                                    f"'{title}' returned successfully!"
                                )
                                st.rerun()
                            else:
                                st.error("Unable to return this book.")

            else:
                st.info("You have no currently borrowed books.")

            st.markdown("### 📚 Borrowing History")

            if returned_records:
                for record in returned_records:
                    with st.container(border=True):
                        st.markdown(f"#### 📘 {record[1]}")
                        st.write("Author:", record[2])
                        st.write("Borrowed on:", record[3])
                        st.write("Due date:", record[4])
                        st.write("Status:", record[5])
            elif not records:
                st.info("Your borrowing history will appear here.")

            # RESERVATION SECTION

            st.markdown("### ⏳ My Reservations")

            reservations = get_student_reservations(student_id)

            if reservations:
                for reservation in reservations:
                    (
                        reservation_id,
                        title,
                        author,
                        queue_time,
                        status,
                        expiry,
                        book_id
                    ) = reservation

                    with st.container(border=True):
                        st.markdown(f"#### 📘 {title}")
                        st.write("Author:", author)
                        st.write("Reserved on:", queue_time)

                        if status == "Ready":
                            st.success("Your book is ready for collection!")
                            st.write("Collect before:", expiry)

                            if st.button(
                                "📚 Collect Book",
                                key=f"collect_{reservation_id}"
                            ):
                                success, message = borrow_reserved_book(
                                    student_id,
                                    reservation_id
                                )

                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)

                        elif status == "Waiting":
                            st.info("You are in the waiting queue.")

                        elif status == "Expired":
                            st.warning("Reservation expired.")

                        elif status == "Completed":
                            st.success("Reservation completed.")

                        elif status == "Cancelled":
                            st.caption("Reservation cancelled.")

                        if status in ("Waiting", "Ready"):
                            if st.button(
                                "Cancel Reservation",
                                key=f"cancel_{reservation_id}"
                            ):
                                success, message = cancel_reservation(
                                    student_id,
                                    reservation_id
                                )

                                if success:
                                    st.success(message)
                                    st.rerun()
                                else:
                                    st.error(message)

            else:
                st.info("You have no reservations yet.")

    # ----------------------------------
    # AI STUDY PLANNER
    # ----------------------------------

    elif menu == "AI Study Planner":
        st.subheader("AI Study Planner")
        st.caption("Create a study schedule whenever you need one.")

        with st.form("study_form"):
            subject = st.text_input(
                "Subject",
                placeholder="Example: Machine Learning"
            )

            topics = st.text_area(
                "Topics to study",
                placeholder="Decision Trees, SVM, Bayesian Learning"
            )

            days = st.number_input(
                "Days available",
                min_value=1,
                max_value=365,
                value=14
            )

            submitted = st.form_submit_button(
                "Generate Study Plan",
                use_container_width=True
            )

        if submitted:
            if not subject.strip() or not topics.strip():
                st.warning("Please enter your subject and topics.")
            else:
                topic_list = [
                    t.strip() for t in topics.split(",") if t.strip()
                ]

                plan = generate_study_plan(topics, int(days))

                st.success("Your study plan is ready!")

                c1, c2 = st.columns(2)
                c1.metric("Total Topics", len(topic_list))
                c2.metric("Duration", f"{int(days)} days")

                st.markdown("### Your Daily Roadmap")

                for item in plan:
                    with st.container(border=True):
                        st.markdown(f"### Day {item['day']}")

                        for topic in item["topics"]:
                            st.write(f"• {topic}")

                        st.caption(item["task"])


# ======================================
# LIBRARIAN DASHBOARD
# ======================================

def librarian_dashboard(user):
    show_brand()
    logout_button("librarian_logout")

    st.divider()
    st.title("Librarian Dashboard")
    st.caption(f"Welcome, {user['full_name']}")

    menu = st.radio(
        "Librarian Navigation",
        ["Reservation Queue", "Inventory Overview"],
        horizontal=True
    )

    if menu == "Reservation Queue":
        st.subheader("📚 Reservation Queue")

        process_reservation_expiries()
        reservations = get_all_reservations()

        if reservations:
            for item in reservations:
                (
                    reservation_id,
                    student_name,
                    email,
                    title,
                    queue_time,
                    status,
                    expiry
                ) = item

                with st.container(border=True):
                    st.markdown(f"#### {title}")
                    st.write("Student:", student_name)
                    st.write("Email:", email)
                    st.write("Reservation ID:", reservation_id)
                    st.write("Requested:", queue_time)
                    st.write("Status:", status)

                    if status == "Ready":
                        st.success(f"Collection deadline: {expiry}")
                    elif status == "Waiting":
                        st.info("Waiting for a returned copy.")
                    elif status == "Expired":
                        st.warning("Reservation expired.")
        else:
            st.info("No reservations have been made yet.")

        if st.button("Refresh Reservation Queue"):
            st.rerun()

    else:
        st.subheader("Inventory Overview")

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                b.title,
                COUNT(c.copy_id),
                SUM(CASE WHEN c.status = 'Available' THEN 1 ELSE 0 END),
                SUM(CASE WHEN c.status = 'Borrowed' THEN 1 ELSE 0 END),
                SUM(CASE WHEN c.status = 'Reserved' THEN 1 ELSE 0 END)
            FROM books b
            LEFT JOIN book_copies c ON b.book_id = c.book_id
            GROUP BY b.book_id
            ORDER BY b.title
        """)

        inventory = cursor.fetchall()
        conn.close()

        for item in inventory:
            with st.container(border=True):
                st.markdown(f"#### {item[0]}")
                st.write("Total copies:", item[1])
                st.write("Available:", item[2] or 0)
                st.write("Borrowed:", item[3] or 0)
                st.write("Reserved:", item[4] or 0)


# ======================================
# ADMIN DASHBOARD
# ======================================

def admin_dashboard(user):
    show_brand()
    logout_button("admin_logout")

    st.divider()
    st.title("Administrator Dashboard")
    st.caption(f"Welcome, {user['full_name']}")

    st.info(
        "User management, librarian creation, "
        "inventory reports and system settings "
        "will be added in a later development stage."
    )


# ======================================
# APPLICATION ROUTING
# ======================================

if st.session_state.user is None:
    show_authentication()

else:
    user = st.session_state.user

    if user["role"] == "student":
        student_dashboard(user)

    elif user["role"] == "librarian":
        librarian_dashboard(user)

    elif user["role"] == "admin":
        admin_dashboard(user)

    else:
        st.error("Unknown user role.")


# ======================================
# FOOTER
# ======================================

render_html("""
<div class="footer">
    StudySphere AI · Intelligent Academic Library Platform
    <br><br>
    Discover Knowledge. Learn Smarter.
</div>
""")
