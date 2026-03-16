import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = 'attendance.db'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # Users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            name TEXT NOT NULL,
            email TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Students table (extends users)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS students (
            user_id INTEGER PRIMARY KEY,
            enrollment_no TEXT UNIQUE NOT NULL,
            course TEXT,
            year INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    
    # Attendance table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            date DATE NOT NULL,
            time TIME NOT NULL,
            FOREIGN KEY (student_id) REFERENCES users(id) ON DELETE CASCADE
        )
    ''')
    
    # Create default admin if not exists
    cursor.execute("SELECT * FROM users WHERE username = 'admin'")
    if not cursor.fetchone():
        hashed_pw = generate_password_hash('admin123')
        cursor.execute(
            "INSERT INTO users (username, password, role, name) VALUES (?, ?, ?, ?)",
            ('admin', hashed_pw, 'admin', 'Administrator')
        )
    
    conn.commit()
    conn.close()

def add_user(username, password, role, name, email=None):
    conn = get_db()
    cursor = conn.cursor()
    hashed = generate_password_hash(password)
    try:
        cursor.execute(
            "INSERT INTO users (username, password, role, name, email) VALUES (?, ?, ?, ?, ?)",
            (username, hashed, role, name, email)
        )
        user_id = cursor.lastrowid
        conn.commit()
        return user_id
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()

def verify_user(username, password):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = cursor.fetchone()
    conn.close()
    if user and check_password_hash(user['password'], password):
        return dict(user)
    return None

def get_user_by_id(user_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
    user = cursor.fetchone()
    conn.close()
    return dict(user) if user else None

def add_student(user_id, enrollment_no, course, year):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO students (user_id, enrollment_no, course, year) VALUES (?, ?, ?, ?)",
        (user_id, enrollment_no, course, year)
    )
    conn.commit()
    conn.close()

def get_all_students():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT u.id, u.name, u.email, s.enrollment_no, s.course, s.year
        FROM users u
        JOIN students s ON u.id = s.user_id
        WHERE u.role = 'student'
    ''')
    students = cursor.fetchall()
    conn.close()
    return [dict(row) for row in students]

def mark_attendance_db(student_id, date, time):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO attendance (student_id, date, time) VALUES (?, ?, ?)",
        (student_id, date, time)
    )
    conn.commit()
    conn.close()

def get_attendance_by_student(student_id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT * FROM attendance
        WHERE student_id = ?
        ORDER BY date DESC, time DESC
    ''', (student_id,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]

def get_all_attendance():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT a.*, u.name, s.enrollment_no
        FROM attendance a
        JOIN users u ON a.student_id = u.id
        JOIN students s ON u.id = s.user_id
        ORDER BY a.date DESC, a.time DESC
    ''')
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]