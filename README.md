# 🛡️ FraudShield – Login Fraud Detection

## Quick Start
```bash
# 1. Install dependencies
pip install flask bcrypt scikit-learn joblib numpy pandas

# 2. Run the app (model trains automatically on first run)
python app.py
```

Open http://localhost:5000

## Credentials
- **Admin:** `admin` / `admin123`
- Register your own accounts at `/register`

## How It Works

Each login is scored 0–100 using:
- **Isolation Forest** (anomaly detection)
- **Random Forest** (fraud classifier)

**Features analyzed:** failed attempts, hours since last login, IP change, login hour, device fingerprint change.

**Decisions:**
- Score < 30 → ✅ Allow
- Score 30–60 → ⚠️ Warn
- Score > 60 → ❌ Block

## Pages
| URL | Description |
|-----|-------------|
| `/` | Landing page |
| `/register` | Create account |
| `/login` | Sign in |
| `/dashboard` | User security overview |
| `/admin` | Admin analytics (admin only) |