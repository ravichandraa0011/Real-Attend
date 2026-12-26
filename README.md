<div align="center">

<img src="docs/su-attendance-banner.jpg" alt="Sharnbasva University Smart QR Attendance Platform" width="100%" />

# Sharnbasva University — Smart QR Attendance Platform

**Real-time, anti-proxy classroom attendance platform built for Sharnbasva University, Kalaburagi.**

Dynamic rotating QR passes &bull; 4-digit classroom PIN &bull; Device fingerprinting &bull; Live projector mode &bull; Official CSV &amp; printable registers &bull; Analytics &amp; shortage alerts

</div>

---

## Why This Platform

Traditional paper registers and static QR attendance tools fail in real classrooms — static links get shared over messaging groups, in-memory trackers lose records on restart, and faculty spend valuable teaching time reconciling proxies.

This platform is architected as a production-ready university attendance suite:

- **Dynamic Rotating QR Codes** — Unique session tokens automatically rotate every 15, 20, 30, or 60 seconds with a 12-second grace window so students mid-scan never fail while screenshots immediately expire.
- **Anti-Proxy Verification** — Optional 4-digit classroom PIN shown only on the projector, paired with client device fingerprinting that flags (or optionally blocks) multiple USNs submitted from the same device.
- **Full-Screen Projector Mode** — High-contrast lecture hall display designed for readability across large classrooms, with live check-in ticker, audio chime toggle, countdown bar, and `Esc` exit.
- **Real-Time Faculty Command Center** — Live polling roster updates, instant USN/name search, status filters (`All`, `Present`, `Absent`, `Flagged`), one-click manual overrides, and bulk session controls.
- **Database-Backed Persistence** — Every department, course, student, session, and attendance record lives in relational storage (SQLite out of the box, PostgreSQL-ready).
- **Analytics & Shortage Alerts** — Historical trend charts across sessions plus per-student attendance percentages flagging anyone below the 75% university requirement.
- **Official Exports & Print Registers** — One-click Excel-compatible UTF-8 CSV exports and print-ready Sharnbasva University attendance registers complete with Faculty & HoD signature blocks.
- **Mobile-First Student Check-In** — Fast search-and-tap check-in for phones on campus Wi-Fi, ending with a timestamped digital receipt and unique reference ID.
- **Automatic LAN IP & Port Detection** — Builds phone-reachable check-in URLs dynamically from the active server port with graceful offline fallback.

---

## Quick Start

### 1. Clone Your Repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd QR-Attendance-System
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Initialize & Seed the Database

```bash
python manage.py migrate
python manage.py seed_university
```

The `seed_university` command populates realistic Sharnbasva University departments (`CSE`, `AI&DS`, `ECE`, `EEE`, `ME`, `CIVIL`, `CSD`), courses, 32 students (`3SU22...` USNs), 6 historical sessions, and 1 live demo session so you can explore the full platform immediately.

To start with a fresh admin account for `/admin/`:

```bash
python manage.py createsuperuser
```

### 4. Run the Server

```bash
python manage.py runserver 0.0.0.0:8080
```

Open your browser at **`http://localhost:8080`** (or **`http://127.0.0.1:8080`**).

> **Port configuration:** The platform automatically matches the port you pass to `runserver`. You can also set the `PORT` environment variable (default `8080`).

### Windows Firewall (For Campus Wi-Fi Scanning)

If students on the same Wi-Fi cannot reach your machine, allow inbound TCP traffic on port `8080` in **Windows Defender Firewall → Advanced Settings → Inbound Rules → New Rule → Port → TCP 8080 → Allow the connection**.

---

## Key Routes

| Route | Description |
| --- | --- |
| `/` | Live Faculty Command Center (QR station, KPIs, live roster, bulk actions) |
| `/projector/<session_id>/` | Full-screen lecture hall projector view with rotating QR & audio chime |
| `/history/` | Session history, attendance trend chart, exports & cleanup |
| `/roster/` | Student & course management with 75% shortage warnings |
| `/sessions/<session_id>/report/` | Printable official Sharnbasva University attendance register |
| `/checkin/<token>/` | Mobile-first student QR check-in page |
| `/receipt/<record_id>/` | Verified attendance confirmation receipt |
| `/admin/` | Branded Django administration console |

### REST API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/sessions/start/` | Create and launch a new attendance session |
| `GET` | `/api/sessions/<id>/state/` | Live JSON state (counts, roster, QR token, countdown) |
| `GET` | `/api/sessions/<id>/qr/` | Dynamic PNG QR image for the current rotating token |
| `POST` | `/api/sessions/<id>/rotate/` | Force immediate QR token rotation |
| `POST` | `/api/sessions/<id>/toggle/` | Manually mark or unmark a student |
| `POST` | `/api/sessions/<id>/bulk/` | Bulk actions (`mark_all_present`, `clear_flags`, `clear_all`) |
| `POST` | `/api/sessions/<id>/end/` | Close an active session |
| `POST` | `/api/sessions/<id>/reopen/` | Reopen a closed session with a fresh QR token |
| `POST` | `/api/sessions/<id>/delete/` | Delete a session and its records |
| `GET` | `/api/sessions/<id>/export/` | Download Excel-compatible UTF-8 CSV sheet |

---

## Project Structure

```text
QR_Attendance_System/      # Settings, env configuration, URL routing, WSGI/ASGI
FacultyView/               # Core models, seed command, APIs, dashboards & reports
  management/commands/     # `seed_university` demo data generator
  static/FacultyView/      # Design system CSS & generated QR fallback
  templates/FacultyView/   # Console, projector, history, roster, print report
StudentView/               # Token validation, anti-proxy check-in & receipts
  templates/StudentView/   # Mobile check-in, verified receipt & status pages
templates/                 # Shared base shell & institutional header
docs/                      # Brand visual assets
```

---

## Environment Variables (Optional / Production)

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8080` | Default server port for QR URLs and CSRF origins |
| `DJANGO_SECRET_KEY` | dev key | Strong secret key for production deployments |
| `DJANGO_DEBUG` | `True` | Set to `False` in production |
| `DJANGO_ALLOWED_HOSTS` | local + LAN IP | Comma-separated extra hostnames/domains |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | local + LAN URL | Comma-separated HTTPS/custom origin URLs |

---

## Running Tests

```bash
python manage.py test
```

---

## Ownership

Built and maintained for **Sharnbasva University, Kalaburagi, Karnataka**.
