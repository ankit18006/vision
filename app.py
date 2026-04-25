"""
Vision Academy - Student Management System
Flask Web Application | Production Ready
"""

import os
import sqlite3
from functools import wraps
from datetime import datetime
from flask import (Flask, render_template, request, redirect,
                   url_for, session, flash, g, jsonify)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'vision-academy-secret-2024')

DATABASE = 'vision_academy.db'

# ──────────────────────────────────────────────
# DATABASE
# ──────────────────────────────────────────────

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_db(exc):
    db = getattr(g, '_database', None)
    if db:
        db.close()

def init_db():
    with app.app_context():
        db = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        c = db.cursor()

        # Users
        c.execute('''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')

        # Students
        c.execute('''CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            standard TEXT NOT NULL,
            medium TEXT NOT NULL,
            subject TEXT NOT NULL,
            parent_name TEXT,
            phone TEXT,
            fee_paid REAL DEFAULT 0,
            fee_total REAL DEFAULT 0,
            status TEXT DEFAULT 'Active',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')

        # Homework
        c.execute('''CREATE TABLE IF NOT EXISTS homework (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            student_id INTEGER,
            standard TEXT NOT NULL,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            due_date TEXT,
            status TEXT DEFAULT 'Pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')

        # Tests
        c.execute('''CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            standard TEXT NOT NULL,
            subject TEXT NOT NULL,
            test_name TEXT NOT NULL,
            total_marks INTEGER DEFAULT 100,
            test_date TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )''')

        # Results
        c.execute('''CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id INTEGER NOT NULL,
            student_id INTEGER NOT NULL,
            marks_obtained REAL DEFAULT 0,
            grade TEXT,
            remarks TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (test_id) REFERENCES tests(id),
            FOREIGN KEY (student_id) REFERENCES students(id)
        )''')

        # Contact messages
        c.execute('''CREATE TABLE IF NOT EXISTS contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT,
            message TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )''')

        # Seed admin
        if not db.execute("SELECT id FROM users WHERE email='admin@example.com'").fetchone():
            db.execute("INSERT INTO users (name,email,password,role) VALUES (?,?,?,?)",
                ('Admin', 'admin@example.com', generate_password_hash('admin123'), 'admin'))

        db.commit()
        db.close()

# ──────────────────────────────────────────────
# AUTH DECORATORS
# ──────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if 'user_id' not in session:
            flash('Please login to continue.', 'error')
            return redirect(url_for('login'))
        return f(*a, **kw)
    return dec

def admin_required(f):
    @wraps(f)
    def dec(*a, **kw):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*a, **kw)
    return dec

# ──────────────────────────────────────────────
# PUBLIC PAGES
# ──────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/features')
def features():
    return render_template('features.html')

@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        phone = request.form.get('phone', '').strip()
        message = request.form.get('message', '').strip()
        if name and email and message:
            db = get_db()
            db.execute("INSERT INTO contacts (name,email,phone,message) VALUES (?,?,?,?)",
                (name, email, phone, message))
            db.commit()
            flash('Thank you! We will contact you soon.', 'success')
            return redirect(url_for('contact'))
        flash('Please fill all required fields.', 'error')
    return render_template('contact.html')

# ──────────────────────────────────────────────
# AUTH
# ──────────────────────────────────────────────

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        pw = request.form.get('password', '')
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user['password'], pw):
            session['user_id'] = user['id']
            session['name'] = user['name']
            session['email'] = user['email']
            session['role'] = user['role']
            flash('Welcome back, {}!'.format(user['name']), 'success')
            return redirect(url_for('admin_panel') if user['role'] == 'admin' else url_for('dashboard'))
        flash('Invalid email or password.', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        pw = request.form.get('password', '')
        cpw = request.form.get('confirm_password', '')
        if not all([name, email, pw, cpw]):
            flash('All fields required.', 'error')
        elif pw != cpw:
            flash('Passwords do not match.', 'error')
        elif len(pw) < 6:
            flash('Password must be 6+ characters.', 'error')
        else:
            db = get_db()
            if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
                flash('Email already registered.', 'error')
            else:
                db.execute("INSERT INTO users (name,email,password) VALUES (?,?,?)",
                    (name, email, generate_password_hash(pw)))
                db.commit()
                flash('Account created! Please login.', 'success')
                return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('index'))

# ──────────────────────────────────────────────
# USER DASHBOARD
# ──────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    uid = session['user_id']
    students = db.execute(
        "SELECT * FROM students WHERE user_id=? ORDER BY created_at DESC", (uid,)).fetchall()
    homework = db.execute(
        "SELECT * FROM homework WHERE user_id=? ORDER BY created_at DESC LIMIT 10", (uid,)).fetchall()
    tests = db.execute(
        "SELECT * FROM tests WHERE user_id=? ORDER BY created_at DESC LIMIT 10", (uid,)).fetchall()

    total_students = len(students)
    active_students = sum(1 for s in students if s['status'] == 'Active')
    pending_hw = sum(1 for h in homework if h['status'] == 'Pending')
    total_tests = len(tests)

    # Chart: students by standard
    std_counts = {}
    for s in students:
        std_counts[s['standard']] = std_counts.get(s['standard'], 0) + 1

    # Fee collection
    total_fee = sum(s['fee_total'] for s in students)
    paid_fee = sum(s['fee_paid'] for s in students)

    return render_template('dashboard.html',
        students=students, homework=homework, tests=tests,
        total_students=total_students, active_students=active_students,
        pending_hw=pending_hw, total_tests=total_tests,
        std_counts=std_counts, total_fee=total_fee, paid_fee=paid_fee
    )

# --- Students CRUD ---
@app.route('/add_student', methods=['POST'])
@login_required
def add_student():
    db = get_db()
    db.execute("""INSERT INTO students
        (user_id,name,standard,medium,subject,parent_name,phone,fee_paid,fee_total,status)
        VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (session['user_id'],
         request.form.get('name'),
         request.form.get('standard'),
         request.form.get('medium'),
         request.form.get('subject'),
         request.form.get('parent_name',''),
         request.form.get('phone',''),
         float(request.form.get('fee_paid', 0)),
         float(request.form.get('fee_total', 0)),
         request.form.get('status','Active')))
    db.commit()
    flash('Student added!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/edit_student/<int:sid>', methods=['POST'])
@login_required
def edit_student(sid):
    db = get_db()
    s = db.execute("SELECT id FROM students WHERE id=? AND user_id=?",
        (sid, session['user_id'])).fetchone()
    if not s:
        flash('Not found.', 'error')
        return redirect(url_for('dashboard'))
    db.execute("""UPDATE students SET
        name=?,standard=?,medium=?,subject=?,parent_name=?,
        phone=?,fee_paid=?,fee_total=?,status=? WHERE id=?""",
        (request.form.get('name'),
         request.form.get('standard'),
         request.form.get('medium'),
         request.form.get('subject'),
         request.form.get('parent_name',''),
         request.form.get('phone',''),
         float(request.form.get('fee_paid', 0)),
         float(request.form.get('fee_total', 0)),
         request.form.get('status','Active'),
         sid))
    db.commit()
    flash('Student updated!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/delete_student/<int:sid>', methods=['POST'])
@login_required
def delete_student(sid):
    db = get_db()
    db.execute("DELETE FROM students WHERE id=? AND user_id=?",
        (sid, session['user_id']))
    db.commit()
    flash('Student removed.', 'success')
    return redirect(url_for('dashboard'))

# --- Homework CRUD ---
@app.route('/add_homework', methods=['POST'])
@login_required
def add_homework():
    db = get_db()
    db.execute("""INSERT INTO homework
        (user_id,standard,subject,title,description,due_date,status)
        VALUES (?,?,?,?,?,?,?)""",
        (session['user_id'],
         request.form.get('standard'),
         request.form.get('subject'),
         request.form.get('title'),
         request.form.get('description',''),
         request.form.get('due_date',''),
         request.form.get('status','Pending')))
    db.commit()
    flash('Homework added!', 'success')
    return redirect(url_for('dashboard') + '#homework')

@app.route('/delete_homework/<int:hid>', methods=['POST'])
@login_required
def delete_homework(hid):
    db = get_db()
    db.execute("DELETE FROM homework WHERE id=? AND user_id=?",
        (hid, session['user_id']))
    db.commit()
    flash('Homework deleted.', 'success')
    return redirect(url_for('dashboard') + '#homework')

# --- Tests CRUD ---
@app.route('/add_test', methods=['POST'])
@login_required
def add_test():
    db = get_db()
    db.execute("""INSERT INTO tests
        (user_id,standard,subject,test_name,total_marks,test_date)
        VALUES (?,?,?,?,?,?)""",
        (session['user_id'],
         request.form.get('standard'),
         request.form.get('subject'),
         request.form.get('test_name'),
         int(request.form.get('total_marks', 100)),
         request.form.get('test_date','')))
    db.commit()
    flash('Test scheduled!', 'success')
    return redirect(url_for('dashboard') + '#tests')

@app.route('/delete_test/<int:tid>', methods=['POST'])
@login_required
def delete_test(tid):
    db = get_db()
    db.execute("DELETE FROM tests WHERE id=? AND user_id=?",
        (tid, session['user_id']))
    db.commit()
    flash('Test deleted.', 'success')
    return redirect(url_for('dashboard') + '#tests')

# ──────────────────────────────────────────────
# ADMIN PANEL
# ──────────────────────────────────────────────

@app.route('/admin')
@admin_required
def admin_panel():
    db = get_db()
    users = db.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    students = db.execute("""
        SELECT s.*, u.name as teacher_name
        FROM students s JOIN users u ON s.user_id=u.id
        ORDER BY s.created_at DESC""").fetchall()
    homework = db.execute("""
        SELECT h.*, u.name as teacher_name
        FROM homework h JOIN users u ON h.user_id=u.id
        ORDER BY h.created_at DESC""").fetchall()
    tests = db.execute("""
        SELECT t.*, u.name as teacher_name
        FROM tests t JOIN users u ON t.user_id=u.id
        ORDER BY t.created_at DESC""").fetchall()
    contacts = db.execute(
        "SELECT * FROM contacts ORDER BY created_at DESC").fetchall()

    total_users = len(users)
    total_students = len(students)
    active_students = sum(1 for s in students if s['status'] == 'Active')
    total_hw = len(homework)
    total_contacts = len(contacts)

    # Standard distribution
    std_counts = {}
    for s in students:
        std_counts[s['standard']] = std_counts.get(s['standard'], 0) + 1

    # Medium distribution
    medium_counts = {}
    for s in students:
        medium_counts[s['medium']] = medium_counts.get(s['medium'], 0) + 1

    return render_template('admin.html',
        users=users, students=students, homework=homework,
        tests=tests, contacts=contacts,
        total_users=total_users, total_students=total_students,
        active_students=active_students, total_hw=total_hw,
        total_contacts=total_contacts,
        std_counts=std_counts, medium_counts=medium_counts
    )

@app.route('/admin/delete_user/<int:uid>', methods=['POST'])
@admin_required
def delete_user(uid):
    if uid == session['user_id']:
        flash('Cannot delete yourself.', 'error')
        return redirect(url_for('admin_panel'))
    db = get_db()
    db.execute("DELETE FROM students WHERE user_id=?", (uid,))
    db.execute("DELETE FROM homework WHERE user_id=?", (uid,))
    db.execute("DELETE FROM tests WHERE user_id=?", (uid,))
    db.execute("DELETE FROM users WHERE id=?", (uid,))
    db.commit()
    flash('User deleted.', 'success')
    return redirect(url_for('admin_panel'))

# ──────────────────────────────────────────────
# INIT + RUN
# ──────────────────────────────────────────────
init_db()

if __name__ == '__main__':
    app.run(debug=False)
