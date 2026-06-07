from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
from datetime import datetime, timedelta
from functools import wraps
import json

app = Flask(__name__)
app.secret_key = 'sfwms_secret_key_2024'
DATABASE = 'instance/sfwms.db'

# ─── DB Helpers ───────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    os.makedirs('instance', exist_ok=True)
    db = get_db()
    db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS waste_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit TEXT NOT NULL,
            reason TEXT NOT NULL,
            category TEXT NOT NULL,
            waste_date TEXT NOT NULL,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS donations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            quantity REAL NOT NULL,
            unit TEXT NOT NULL,
            expiry_date TEXT,
            pickup_address TEXT NOT NULL,
            contact TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS tips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            category TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
    ''')
    # Seed admin
    existing = db.execute("SELECT id FROM users WHERE email='admin@sfwms.com'").fetchone()
    if not existing:
        db.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
                   ('Admin', 'admin@sfwms.com', generate_password_hash('admin123'), 'admin'))
    # Seed tips
    tip_count = db.execute("SELECT COUNT(*) FROM tips").fetchone()[0]
    if tip_count == 0:
        tips = [
            ('Plan Your Meals', 'Create a weekly meal plan before grocery shopping to buy only what you need.', 'Planning'),
            ('First In, First Out', 'Arrange your fridge so older items are at the front and newer ones at the back.', 'Storage'),
            ('Proper Storage', 'Store fruits and vegetables separately; many fruits emit ethylene gas that spoils veggies.', 'Storage'),
            ('Freeze Before Spoiling', 'Freeze bread, meat, and leftovers before they go bad to extend their life.', 'Storage'),
            ('Use Leftovers Creatively', 'Transform leftovers into new meals — yesterday\'s rice can become fried rice today.', 'Cooking'),
            ('Smart Portions', 'Cook and serve appropriate portions to avoid plate waste.', 'Cooking'),
            ('Composting', 'Unavoidable food scraps can be composted to enrich soil and reduce landfill waste.', 'Recycling'),
            ('Check Expiry Dates', 'Regularly audit your pantry and fridge to use items approaching their expiry date first.', 'Planning'),
        ]
        db.executemany("INSERT INTO tips (title, content, category) VALUES (?, ?, ?)", tips)
    db.commit()
    db.close()

# ─── Auth Decorators ──────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session or session.get('role') != 'admin':
            flash('Admin access required.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated

# ─── Auth Routes ──────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        db = get_db()
        if db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone():
            flash('Email already registered.', 'danger')
            db.close()
            return render_template('register.html')
        db.execute("INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                   (name, email, generate_password_hash(password)))
        db.commit()
        db.close()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        db.close()
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['role'] = user['role']
            if user['role'] == 'admin':
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─── User Dashboard ───────────────────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    uid = session['user_id']
    total_waste = db.execute("SELECT COALESCE(SUM(quantity),0) FROM waste_records WHERE user_id=?", (uid,)).fetchone()[0]
    total_records = db.execute("SELECT COUNT(*) FROM waste_records WHERE user_id=?", (uid,)).fetchone()[0]
    donations = db.execute("SELECT COUNT(*) FROM donations WHERE user_id=?", (uid,)).fetchone()[0]
    recent = db.execute("SELECT * FROM waste_records WHERE user_id=? ORDER BY waste_date DESC LIMIT 5", (uid,)).fetchall()
    # Monthly data for chart
    monthly = db.execute("""
        SELECT strftime('%Y-%m', waste_date) as month, SUM(quantity) as total
        FROM waste_records WHERE user_id=?
        GROUP BY month ORDER BY month DESC LIMIT 6
    """, (uid,)).fetchall()
    # Category breakdown
    categories = db.execute("""
        SELECT category, SUM(quantity) as total
        FROM waste_records WHERE user_id=?
        GROUP BY category
    """, (uid,)).fetchall()
    tips = db.execute("SELECT * FROM tips ORDER BY RANDOM() LIMIT 3").fetchall()
    db.close()
    return render_template('dashboard.html',
        total_waste=round(total_waste, 2),
        total_records=total_records,
        donations=donations,
        recent=recent,
        monthly=list(monthly),
        categories=list(categories),
        tips=tips
    )

# ─── Waste Tracking ───────────────────────────────────────────────────────────

@app.route('/waste')
@login_required
def waste_list():
    db = get_db()
    uid = session['user_id']
    records = db.execute("SELECT * FROM waste_records WHERE user_id=? ORDER BY waste_date DESC", (uid,)).fetchall()
    db.close()
    return render_template('waste_list.html', records=records)

@app.route('/waste/add', methods=['GET', 'POST'])
@login_required
def waste_add():
    if request.method == 'POST':
        db = get_db()
        db.execute("""INSERT INTO waste_records (user_id, food_name, quantity, unit, reason, category, waste_date, notes)
                      VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                   (session['user_id'], request.form['food_name'], float(request.form['quantity']),
                    request.form['unit'], request.form['reason'], request.form['category'],
                    request.form['waste_date'], request.form.get('notes', '')))
        db.commit()
        db.close()
        flash('Waste record added successfully!', 'success')
        return redirect(url_for('waste_list'))
    return render_template('waste_add.html', today=datetime.today().strftime('%Y-%m-%d'))

@app.route('/waste/edit/<int:wid>', methods=['GET', 'POST'])
@login_required
def waste_edit(wid):
    db = get_db()
    record = db.execute("SELECT * FROM waste_records WHERE id=? AND user_id=?", (wid, session['user_id'])).fetchone()
    if not record:
        db.close()
        flash('Record not found.', 'danger')
        return redirect(url_for('waste_list'))
    if request.method == 'POST':
        db.execute("""UPDATE waste_records SET food_name=?, quantity=?, unit=?, reason=?,
                      category=?, waste_date=?, notes=? WHERE id=?""",
                   (request.form['food_name'], float(request.form['quantity']), request.form['unit'],
                    request.form['reason'], request.form['category'], request.form['waste_date'],
                    request.form.get('notes', ''), wid))
        db.commit()
        db.close()
        flash('Record updated!', 'success')
        return redirect(url_for('waste_list'))
    db.close()
    return render_template('waste_edit.html', record=record)

@app.route('/waste/delete/<int:wid>', methods=['POST'])
@login_required
def waste_delete(wid):
    db = get_db()
    db.execute("DELETE FROM waste_records WHERE id=? AND user_id=?", (wid, session['user_id']))
    db.commit()
    db.close()
    flash('Record deleted.', 'info')
    return redirect(url_for('waste_list'))

# ─── Donations ────────────────────────────────────────────────────────────────

@app.route('/donations')
@login_required
def donation_list():
    db = get_db()
    uid = session['user_id']
    my_donations = db.execute("SELECT * FROM donations WHERE user_id=? ORDER BY created_at DESC", (uid,)).fetchall()
    available = db.execute("SELECT d.*, u.name as donor_name FROM donations d JOIN users u ON d.user_id=u.id WHERE d.status='pending' AND d.user_id!=? ORDER BY d.created_at DESC", (uid,)).fetchall()
    db.close()
    return render_template('donations.html', my_donations=my_donations, available=available)

@app.route('/donations/add', methods=['GET', 'POST'])
@login_required
def donation_add():
    if request.method == 'POST':
        db = get_db()
        db.execute("""INSERT INTO donations (user_id, food_name, quantity, unit, expiry_date, pickup_address, contact)
                      VALUES (?, ?, ?, ?, ?, ?, ?)""",
                   (session['user_id'], request.form['food_name'], float(request.form['quantity']),
                    request.form['unit'], request.form.get('expiry_date', ''),
                    request.form['pickup_address'], request.form['contact']))
        db.commit()
        db.close()
        flash('Donation posted successfully!', 'success')
        return redirect(url_for('donation_list'))
    return render_template('donation_add.html', today=datetime.today().strftime('%Y-%m-%d'))

@app.route('/donations/update_status/<int:did>', methods=['POST'])
@login_required
def donation_update_status(did):
    db = get_db()
    db.execute("UPDATE donations SET status=? WHERE id=? AND user_id=?",
               (request.form['status'], did, session['user_id']))
    db.commit()
    db.close()
    flash('Donation status updated!', 'success')
    return redirect(url_for('donation_list'))

# ─── Analysis ─────────────────────────────────────────────────────────────────

@app.route('/analysis')
@login_required
def analysis():
    db = get_db()
    uid = session['user_id']
    monthly = db.execute("""
        SELECT strftime('%Y-%m', waste_date) as month, SUM(quantity) as total, COUNT(*) as count
        FROM waste_records WHERE user_id=?
        GROUP BY month ORDER BY month DESC LIMIT 12
    """, (uid,)).fetchall()
    categories = db.execute("""
        SELECT category, SUM(quantity) as total, COUNT(*) as count
        FROM waste_records WHERE user_id=? GROUP BY category
    """, (uid,)).fetchall()
    reasons = db.execute("""
        SELECT reason, COUNT(*) as count
        FROM waste_records WHERE user_id=? GROUP BY reason ORDER BY count DESC
    """, (uid,)).fetchall()
    weekly = db.execute("""
        SELECT strftime('%W', waste_date) as week, SUM(quantity) as total
        FROM waste_records WHERE user_id=? AND waste_date >= date('now', '-90 days')
        GROUP BY week ORDER BY week
    """, (uid,)).fetchall()
    db.close()
    return render_template('analysis.html',
        monthly=list(monthly), categories=list(categories),
        reasons=list(reasons), weekly=list(weekly))

# ─── Tips ─────────────────────────────────────────────────────────────────────

@app.route('/tips')
@login_required
def tips():
    db = get_db()
    all_tips = db.execute("SELECT * FROM tips ORDER BY category").fetchall()
    db.close()
    return render_template('tips.html', tips=all_tips)

# ─── Admin Dashboard ──────────────────────────────────────────────────────────

@app.route('/admin')
@admin_required
def admin_dashboard():
    db = get_db()
    total_users = db.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0]
    total_waste = db.execute("SELECT COALESCE(SUM(quantity),0) FROM waste_records").fetchone()[0]
    total_donations = db.execute("SELECT COUNT(*) FROM donations").fetchone()[0]
    pending_donations = db.execute("SELECT COUNT(*) FROM donations WHERE status='pending'").fetchone()[0]
    users = db.execute("""
        SELECT u.*, COUNT(w.id) as waste_count, COALESCE(SUM(w.quantity),0) as total_waste
        FROM users u LEFT JOIN waste_records w ON u.id=w.user_id
        WHERE u.role='user' GROUP BY u.id ORDER BY total_waste DESC
    """).fetchall()
    monthly = db.execute("""
        SELECT strftime('%Y-%m', waste_date) as month, SUM(quantity) as total
        FROM waste_records GROUP BY month ORDER BY month DESC LIMIT 12
    """).fetchall()
    categories = db.execute("""
        SELECT category, SUM(quantity) as total FROM waste_records GROUP BY category
    """).fetchall()
    all_donations = db.execute("""
        SELECT d.*, u.name as donor_name FROM donations d JOIN users u ON d.user_id=u.id
        ORDER BY d.created_at DESC LIMIT 20
    """).fetchall()
    db.close()
    return render_template('admin.html',
        total_users=total_users, total_waste=round(total_waste, 2),
        total_donations=total_donations, pending_donations=pending_donations,
        users=list(users), monthly=list(monthly),
        categories=list(categories), all_donations=list(all_donations))

@app.route('/admin/delete_user/<int:uid>', methods=['POST'])
@admin_required
def admin_delete_user(uid):
    db = get_db()
    db.execute("DELETE FROM waste_records WHERE user_id=?", (uid,))
    db.execute("DELETE FROM donations WHERE user_id=?", (uid,))
    db.execute("DELETE FROM users WHERE id=? AND role='user'", (uid,))
    db.commit()
    db.close()
    flash('User deleted.', 'info')
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/update_donation/<int:did>', methods=['POST'])
@admin_required
def admin_update_donation(did):
    db = get_db()
    db.execute("UPDATE donations SET status=? WHERE id=?", (request.form['status'], did))
    db.commit()
    db.close()
    flash('Donation status updated!', 'success')
    return redirect(url_for('admin_dashboard'))

# ─── API for Charts ───────────────────────────────────────────────────────────

@app.route('/api/waste_data')
@login_required
def api_waste_data():
    db = get_db()
    uid = session['user_id']
    monthly = db.execute("""
        SELECT strftime('%b %Y', waste_date) as month, SUM(quantity) as total
        FROM waste_records WHERE user_id=? GROUP BY strftime('%Y-%m', waste_date)
        ORDER BY waste_date ASC LIMIT 6
    """, (uid,)).fetchall()
    db.close()
    return jsonify({'labels': [r['month'] for r in monthly], 'data': [r['total'] for r in monthly]})

if __name__ == '__main__':
    init_db()
    app.run(debug=True)
