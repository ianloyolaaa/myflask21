# db/dbhelper.py - FINAL COMPLETE VERSION WITH ATTENDANCE CHECK

import sqlite3
from datetime import datetime

DATABASE_NAME = 'attendance_system.db'

def get_db_connection():
    """Establishes a connection to the SQLite database."""
    conn = sqlite3.connect(DATABASE_NAME)
    conn.row_factory = sqlite3.Row
    return conn

def setup_database():
    """Initializes the database tables if they don't exist."""
    conn = get_db_connection()
    c = conn.cursor()
    
    # 1. Users Table (Admin/System Users)
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0
        );
    ''')

    # 2. Students Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS students (
            idno TEXT PRIMARY KEY,
            lastname TEXT NOT NULL,
            firstname TEXT NOT NULL,
            course TEXT NOT NULL,
            level TEXT NOT NULL,
            photo_filename TEXT
        );
    ''')

    # 3. Attendance Table
    c.execute('''
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            idno TEXT NOT NULL,
            time_in TEXT NOT NULL,
            FOREIGN KEY (idno) REFERENCES students(idno)
        );
    ''')
    
    conn.commit()
    
    # Insert default admin user if not exists
    c.execute("SELECT id FROM users WHERE is_admin = 1")
    if c.fetchone() is None:
        c.execute("INSERT INTO users (name, email, password, is_admin) VALUES (?, ?, ?, ?)", 
                  ('Admin User', 'admin@school.edu', 'password123', 1))
        c.execute("INSERT INTO users (name, email, password, is_admin) VALUES (?, ?, ?, ?)", 
                  ('User One', 'user1@school.edu', 'userpass', 0))
        conn.commit()

    conn.close()

# --- New: Attendance Completion Check ---
def is_attendance_complete():
    """Returns True if all students have at least one attendance record today."""
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM students")
    total_students = c.fetchone()[0]

    c.execute("SELECT COUNT(DISTINCT idno) FROM attendance WHERE date(time_in) = date('now')")
    attended_students = c.fetchone()[0]

    conn.close()
    return attended_students >= total_students  # True if all students logged today

# --- User Management Functions ---

def get_user_by_id(user_id):
    """Fetches a user from the database by their ID."""
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_by_email(email):
    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return dict(user) if user else None

def get_all_users():
    conn = get_db_connection()
    users = conn.execute("SELECT id, name, email, password, is_admin FROM users ORDER BY is_admin DESC, id ASC").fetchall()
    conn.close()
    return [dict(user) for user in users]

def add_system_user(name, email, password):
    conn = get_db_connection()
    try:
        conn.execute("INSERT INTO users (name, email, password, is_admin) VALUES (?, ?, ?, 0)", 
                     (name, email, password))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def delete_user(user_id):
    """Deletes a user from the database."""
    conn = get_db_connection()
    if user_id != 1:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()
        return True
    conn.close()
    return False

def update_user(user_id, email, password):
    """
    Updates the email and password for an existing system user.
    Allows updating the password even if the email is unchanged.
    Returns True if successful, False if the new email conflicts with another user.
    """
    conn = get_db_connection()
    try:
        # Check if the email exists for another user
        existing = conn.execute("SELECT id FROM users WHERE email = ? AND id != ?", (email, user_id)).fetchone()
        if existing:
            return False  # Email already in use by another user

        # Update user
        conn.execute('''
            UPDATE users
            SET email = ?, password = ?
            WHERE id = ?
        ''', (email, password, user_id))
        conn.commit()
        return True
    finally:
        conn.close()

# --- Student Management Functions ---

def get_all_students():
    conn = get_db_connection()
    students = conn.execute("SELECT * FROM students ORDER BY idno ASC").fetchall()
    conn.close()
    return [dict(s) for s in students]

def get_student_by_idno(idno):
    conn = get_db_connection()
    student = conn.execute("SELECT * FROM students WHERE idno = ?", (idno,)).fetchone()
    conn.close()
    return dict(student) if student else None

def add_student(idno, lastname, firstname, course, level, photo_filename):
    conn = get_db_connection()
    try:
        conn.execute("INSERT INTO students (idno, lastname, firstname, course, level, photo_filename) VALUES (?, ?, ?, ?, ?, ?)",
                     (idno, lastname, firstname, course, level, photo_filename))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def update_student(idno, lastname, firstname, course, level, photo_filename):
    conn = get_db_connection()
    conn.execute('''
        UPDATE students
        SET lastname = ?, 
            firstname = ?, 
            course = ?, 
            level = ?, 
            photo_filename = ?
        WHERE idno = ?
    ''', (lastname, firstname, course, level, photo_filename, idno))
    conn.commit()
    conn.close()
    return True

def delete_student(idno, photo_filename):
    conn = get_db_connection()
    conn.execute("DELETE FROM attendance WHERE idno = ?", (idno,))
    conn.execute("DELETE FROM students WHERE idno = ?", (idno,))
    conn.commit()
    conn.close()
    return True

# --- Attendance Functions ---

def record_attendance(idno):
    conn = get_db_connection()
    time_in = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute("INSERT INTO attendance (idno, time_in) VALUES (?, ?)", (idno, time_in))
    conn.commit()
    conn.close()
    return time_in

def get_attendance_by_date(date_str):
    conn = get_db_connection()
    attendance_records = conn.execute(f"""
        SELECT s.idno, s.lastname, s.firstname, s.course, s.level, MAX(a.time_in) as time_in
        FROM attendance a
        JOIN students s ON a.idno = s.idno
        WHERE a.time_in LIKE '{date_str}%'
        GROUP BY s.idno, s.lastname, s.firstname, s.course, s.level
        ORDER BY time_in DESC
    """).fetchall()
    conn.close()
    return [dict(r) for r in attendance_records]
