# Smart Traffic Violation Logger 🚓

A Flask + SQLAlchemy web app for traffic police to log violations, track payment
status, and generate a QR-coded digital challan that links to a public status page.

## Features

- **Officer login** (Flask-Login) — only logged-in officers can add/edit records
- **Add Violation** — vehicle number, violation type, location, date, fine amount
- **View / Search History** — filter by vehicle number, violation type, status, date range
- **Update Status** — one-click toggle between Unpaid ↔ Paid
- **Digital Challan + QR Code** — each violation gets a unique challan ID and QR code
- **Public Status Page** — scanning the QR code opens a no-login page showing the
  violation details and payment status
- **Dashboard** — quick stats: total violations, paid/unpaid counts, fines collected/pending
- **Bootstrap 5 UI** — responsive, clean interface

## Project Structure

```
traffic_logger/
├── app.py                  # Flask app & all routes
├── models.py                # Officer & Violation SQLAlchemy models
├── config.py                 # App configuration
├── requirements.txt
├── static/
│   ├── css/style.css
│   └── qrcodes/               # (QR codes are generated on the fly, not stored)
├── templates/
│   ├── base.html
│   ├── login.html
│   ├── dashboard.html
│   ├── add_violation.html
│   ├── view_history.html
│   ├── challan.html            # officer view with QR code
│   ├── public_status.html      # what scanning the QR opens
│   └── 404.html
└── instance/
    └── traffic.db            # SQLite DB (auto-created on first run)
```

## Setup & Run

1. **Create a virtual environment (recommended)**
   ```bash
   python -m venv venv
   source venv/bin/activate      # Windows: venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Run the app**
   ```bash
   python app.py
   ```
   The database and a default officer account are created automatically on first run:
   - Username: `admin`
   - Password: `admin123`

   Change this password (or create new officer accounts) before using this in production —
   see "Creating more officer accounts" below.

4. Open **http://127.0.0.1:5000** in your browser and log in.

Alternatively, you can use the Flask CLI to (re)initialize the database:
```bash
export FLASK_APP=app.py        # Windows: set FLASK_APP=app.py
flask init-db
```

## How the QR code / public status page works

1. When an officer adds a violation, a unique `challan_id` (UUID) is generated.
2. The **Challan** page (`/challan/<challan_id>`) shows the violation details plus
   a QR code image, rendered dynamically at `/qrcode/<challan_id>.png` using the
   `qrcode` library (no image files are stored on disk).
3. The QR code encodes a link to `/status/<challan_id>` — a **public** page (no login
   required) that shows the violation details and whether the fine is Paid or Unpaid.
4. If you deploy this app to a real domain, set the `PUBLIC_BASE_URL` environment
   variable (see `config.py`) so QR codes point to your live URL instead of
   `http://127.0.0.1:5000`.

## Creating more officer accounts

The simplest way is via the Flask shell:
```bash
flask shell
```
```python
from models import db, Officer
o = Officer(username="officer2", badge_number="TN-0452")
o.set_password("choose-a-strong-password")
db.session.add(o)
db.session.commit()
```

## Notes / Possible Extensions

- Add role-based access (e.g. senior officer vs constable) using an extra `role` column.
- Add a payment gateway integration so "Mark as Paid" happens automatically after
  online payment instead of manually by an officer.
- Export violation history to CSV/PDF from the History page.
- Add pagination to the History table for large datasets.
- Deploy with a production server (e.g. Gunicorn) and switch `SQLALCHEMY_DATABASE_URI`
  to PostgreSQL/MySQL for multi-user concurrency.
