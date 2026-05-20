from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import psycopg2
from psycopg2.extras import RealDictCursor
import bcrypt
import joblib
import numpy as np
import os
from datetime import datetime, timedelta, date
from decimal import Decimal

app = Flask(__name__)
app.secret_key = os.urandom(24)
app.permanent_session_lifetime = timedelta(hours=2)

# ── RDS Configuration ──────────────────────────────────────────────────────
DB_CONFIG = {
    'host': os.environ.get('DB_HOST', 'fraudeshield-db.ch2sw6as2kdt.ap-southeast-2.rds.amazonaws.com'),
    'port': os.environ.get('DB_PORT', '5432'),
    'database': os.environ.get('DB_NAME', 'fraudeshield'),
    'user': os.environ.get('DB_USER', 'postgres'),
    'password': os.environ.get('DB_PASSWORD', 'Frauds12345')
}

MODEL_PATH = 'model.pkl'

def get_db():
    conn = psycopg2.connect(
        host=DB_CONFIG['host'],
        port=DB_CONFIG['port'],
        dbname=DB_CONFIG['database'],
        user=DB_CONFIG['user'],
        password=DB_CONFIG['password'],
        cursor_factory=RealDictCursor
    )
    return conn

# ── JSON serializer for datetime/Decimal ───────────────────────────────────
def json_serial(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    return obj

def serialize_row(row):
    d = dict(row)
    for key, val in d.items():
        d[key] = json_serial(val)
    return d

# ── Load or train model ──────────────────────────────────────────────────────
def load_model():
    if not os.path.exists(MODEL_PATH):
        print("model.pkl not found – training now...")
        import train_model
        train_model.train()
    return joblib.load(MODEL_PATH)

model_bundle = load_model()

# ── Database ─────────────────────────────────────────────────────────────────
def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            username VARCHAR(255) UNIQUE NOT NULL,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            is_admin INTEGER DEFAULT 0,
            is_locked INTEGER DEFAULT 0,
            failed_attempts INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_login TIMESTAMP
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS login_attempts (
            id SERIAL PRIMARY KEY,
            user_id INTEGER,
            username VARCHAR(255),
            ip_address TEXT,
            device_fingerprint TEXT,
            success INTEGER,
            risk_score REAL,
            risk_level VARCHAR(50),
            login_hour INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS devices (
            id SERIAL PRIMARY KEY,
            user_id INTEGER,
            fingerprint TEXT,
            user_agent TEXT,
            first_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_seen TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')

    c.execute("SELECT id FROM users WHERE username='admin'")
    existing = c.fetchone()
    if not existing:
        pw = bcrypt.hashpw(b'admin123', bcrypt.gensalt()).decode()
        c.execute(
            "INSERT INTO users (username, email, password_hash, is_admin) VALUES (%s,%s,%s,%s)",
            ('admin', 'admin@fraud.local', pw, 1)
        )
    conn.commit()
    conn.close()

# ── Fraud detection ───────────────────────────────────────────────────────────
def compute_risk_score(user, ip, device_fp, login_hour):
    rf = model_bundle['rf']
    iso = model_bundle['iso']
    scaler = model_bundle['scaler']

    failed_attempts = user['failed_attempts'] if user else 0

    if user and user['last_login']:
        last_login_dt = user['last_login']
        if isinstance(last_login_dt, str):
            last_login_dt = datetime.strptime(last_login_dt, '%Y-%m-%d %H:%M:%S')
        hours_since = (datetime.utcnow() - last_login_dt).total_seconds() / 3600
    else:
        hours_since = 24

    conn = get_db()
    c = conn.cursor()
    c.execute(
        "SELECT ip_address, device_fingerprint FROM login_attempts WHERE user_id=%s AND success=1 ORDER BY created_at DESC LIMIT 1",
        (user['id'],)
    )
    prev_attempt = c.fetchone() if user else None
    conn.close()

    ip_changed = 0 if (prev_attempt and prev_attempt['ip_address'] == ip) else 1
    device_changed = 0 if (prev_attempt and prev_attempt['device_fingerprint'] == device_fp) else 1
    country_changed = 0

    features = np.array([[failed_attempts, min(hours_since, 9999), ip_changed,
                          login_hour, device_changed, country_changed]])
    features_scaled = scaler.transform(features)

    rf_prob = rf.predict_proba(features_scaled)[0][1]
    iso_score = iso.decision_function(features_scaled)[0]

    iso_normalized = max(0, min(1, (-iso_score + 0.5)))

    risk_score = (rf_prob * 0.7 + iso_normalized * 0.3) * 100
    risk_score = round(min(100, max(0, risk_score)), 1)

    if risk_score < 30:
        level = 'low'
    elif risk_score < 60:
        level = 'medium'
    else:
        level = 'high'

    return risk_score, level

# ── Routes ────────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.get_json() or request.form
        username = data.get('username', '').strip()
        email = data.get('email', '').strip()
        password = data.get('password', '')

        if not username or not email or not password:
            return jsonify({'error': 'All fields required'}), 400
        if len(password) < 6:
            return jsonify({'error': 'Password must be at least 6 characters'}), 400

        pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
        conn = get_db()
        c = conn.cursor()
        try:
            c.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (%s,%s,%s)",
                (username, email, pw_hash)
            )
            conn.commit()
            conn.close()
            return jsonify({'success': True, 'message': 'Account created!'})
        except psycopg2.IntegrityError:
            conn.close()
            return jsonify({'error': 'Username or email already exists'}), 400

    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json() or request.form
        username = data.get('username', '').strip()
        password = data.get('password', '')
        device_fp = data.get('device_fingerprint', 'unknown')

        ip = request.remote_addr
        login_hour = datetime.utcnow().hour

        conn = get_db()
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = c.fetchone()

        if not user:
            c.execute(
                "INSERT INTO login_attempts (username, ip_address, device_fingerprint, success, risk_score, risk_level, login_hour) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (username, ip, device_fp, 0, 50, 'medium', login_hour)
            )
            conn.commit()
            conn.close()
            return jsonify({'error': 'Invalid credentials'}), 401

        if user['is_locked']:
            conn.close()
            return jsonify({'error': 'Account is locked. Contact admin.'}), 403

        if user['is_admin'] or not user['last_login']:
            risk_score, risk_level = 10, 'low'
        else:
            risk_score, risk_level = compute_risk_score(dict(user), ip, device_fp, login_hour)

        if not bcrypt.checkpw(password.encode(), user['password_hash'].encode()):
            new_fails = user['failed_attempts'] + 1
            locked = 1 if new_fails >= 5 else 0
            c.execute(
                "UPDATE users SET failed_attempts=%s, is_locked=%s WHERE id=%s",
                (new_fails, locked, user['id'])
            )
            c.execute(
                "INSERT INTO login_attempts (user_id, username, ip_address, device_fingerprint, success, risk_score, risk_level, login_hour) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (user['id'], username, ip, device_fp, 0, risk_score, risk_level, login_hour)
            )
            conn.commit()
            conn.close()
            msg = 'Account locked after 5 failed attempts.' if locked else 'Invalid credentials'
            return jsonify({'error': msg}), 401

        if risk_level == 'high':
            c.execute(
                "INSERT INTO login_attempts (user_id, username, ip_address, device_fingerprint, success, risk_score, risk_level, login_hour) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                (user['id'], username, ip, device_fp, 0, risk_score, risk_level, login_hour)
            )
            conn.commit()
            conn.close()
            return jsonify({'error': f'Login blocked – high fraud risk (score: {risk_score})', 'risk_score': risk_score, 'risk_level': risk_level}), 403

        c.execute("UPDATE users SET failed_attempts=0, last_login=CURRENT_TIMESTAMP WHERE id=%s", (user['id'],))
        c.execute(
            "INSERT INTO login_attempts (user_id, username, ip_address, device_fingerprint, success, risk_score, risk_level, login_hour) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
            (user['id'], username, ip, device_fp, 1, risk_score, risk_level, login_hour)
        )

        c.execute(
            "SELECT id FROM devices WHERE user_id=%s AND fingerprint=%s",
            (user['id'], device_fp)
        )
        dev = c.fetchone()
        ua = request.headers.get('User-Agent', '')
        if dev:
            c.execute("UPDATE devices SET last_seen=CURRENT_TIMESTAMP WHERE id=%s", (dev['id'],))
        else:
            c.execute(
                "INSERT INTO devices (user_id, fingerprint, user_agent) VALUES (%s,%s,%s)",
                (user['id'], device_fp, ua)
            )

        conn.commit()
        conn.close()

        session.permanent = True
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['is_admin'] = bool(user['is_admin'])

        redirect_to = '/admin' if user['is_admin'] else '/dashboard'
        return jsonify({
            'success': True,
            'risk_score': risk_score,
            'risk_level': risk_level,
            'redirect': redirect_to
        })

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['username'])

@app.route('/admin')
def admin():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('login'))
    return render_template('admin.html', username=session['username'])

# ── API endpoints ─────────────────────────────────────────────────────────────
@app.route('/api/dashboard')
def api_dashboard():
    if 'user_id' not in session:
        return jsonify({'error': 'Unauthorized'}), 401
    uid = session['user_id']
    conn = get_db()
    c = conn.cursor()

    c.execute(
        "SELECT * FROM login_attempts WHERE user_id=%s ORDER BY created_at DESC LIMIT 20",
        (uid,)
    )
    attempts = c.fetchall()

    c.execute(
        "SELECT created_at, ip_address, device_fingerprint, risk_score FROM login_attempts WHERE user_id=%s AND success=1 ORDER BY created_at DESC LIMIT 1",
        (uid,)
    )
    last_login = c.fetchone()

    c.execute(
        "SELECT * FROM devices WHERE user_id=%s ORDER BY last_seen DESC",
        (uid,)
    )
    devices = c.fetchall()

    c.execute(
        "SELECT risk_score, created_at FROM login_attempts WHERE user_id=%s ORDER BY created_at DESC LIMIT 10",
        (uid,)
    )
    risk_history = c.fetchall()

    conn.close()

    return jsonify({
        'attempts': [serialize_row(a) for a in attempts],
        'last_login': serialize_row(last_login) if last_login else None,
        'devices': [serialize_row(d) for d in devices],
        'risk_history': [serialize_row(r) for r in risk_history]
    })

@app.route('/api/admin')
def api_admin():
    if not session.get('is_admin'):
        return jsonify({'error': 'Unauthorized'}), 401
    conn = get_db()
    c = conn.cursor()

    c.execute('''
        SELECT DATE(created_at) as day, COUNT(*) as count
        FROM login_attempts WHERE success=0
        AND created_at >= CURRENT_TIMESTAMP - INTERVAL '7 days'
        GROUP BY day ORDER BY day
    ''')
    failed_by_day = c.fetchall()

    c.execute('''
        SELECT risk_level, COUNT(*) as count
        FROM login_attempts GROUP BY risk_level
    ''')
    risk_dist = c.fetchall()

    c.execute('''
        SELECT username, AVG(risk_score) as avg_risk, COUNT(*) as attempts,
               SUM(CASE WHEN success=0 THEN 1 ELSE 0 END) as failures
        FROM login_attempts
        GROUP BY username ORDER BY avg_risk DESC LIMIT 10
    ''')
    risky_users = c.fetchall()

    c.execute(
        "SELECT id, username, email, is_locked, failed_attempts, last_login, created_at FROM users"
    )
    users = c.fetchall()

    conn.close()

    return jsonify({
        'failed_by_day': [serialize_row(r) for r in failed_by_day],
        'risk_dist': [serialize_row(r) for r in risk_dist],
        'risky_users': [serialize_row(r) for r in risky_users],
        'users': [serialize_row(u) for u in users]
    })

@app.route('/api/admin/unlock/<int:user_id>', methods=['POST'])
def unlock_user(user_id):
    if not session.get('is_admin'):
        return jsonify({'error': 'Unauthorized'}), 401
    conn = get_db()
    c = conn.cursor()
    c.execute("UPDATE users SET is_locked=0, failed_attempts=0 WHERE id=%s", (user_id,))
    conn.commit()
    conn.close()
    return jsonify({'success': True})

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)