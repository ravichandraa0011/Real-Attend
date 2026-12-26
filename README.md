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

- **Faculty Authentication & RBAC** — All faculty consoles, reports, exports, and APIs require authenticated staff sign-in (`/login/`). Unauthenticated requests redirect to sign-in or return `401 Unauthorized`; non-staff users receive `403 Forbidden`.
- **Dynamic Rotating QR Codes** — Unique session tokens automatically rotate every 15, 20, 30, or 60 seconds with a 12-second grace window so students mid-scan never fail while screenshots immediately expire.
- **Multi-Layer Anti-Proxy Verification** — Combines a 4-digit classroom PIN (with one-click regeneration and **brute-force lockout** of 60 seconds after 5 failed attempts), client `localStorage` device ID, **signed `HttpOnly` browser cookie**, cohort enrollment verification, and soft IP correlation alerts.
- **Session Auto-Expiry** — Scheduled classroom windows (`10`, `20`, `50`, or `90` minutes) automatically close sessions so forgotten open links cannot be abused later.
- **Privacy-Safe UUID Receipts** — Student confirmation receipts use unguessable UUID URLs (`/receipt/<uuid>/`), preventing sequential receipt enumeration.
- **CSV Formula Injection Protection & Bulk Import** — Attendance exports sanitize leading formula characters (`=`, `+`, `-`, `@`), and faculty can bulk-import entire class rosters via UTF-8 CSV (`/roster/sample-csv/`).
- **Student Self-Service Portal** — Students can check their own subject-wise attendance and 75% eligibility status at `/my-attendance/`.
- **Full-Screen Projector Mode** — High-contrast lecture hall display designed for readability across large classrooms, with live check-in ticker, audio chime toggle, countdown bar, and `Esc` exit.
- **Real-Time Faculty Command Center** — Live polling roster updates, instant USN/name search, status filters (`All`, `Present`, `Absent`, `Flagged`), one-click manual overrides with audit trail (`marked_by`), and bulk session controls.
- **Database-Backed Persistence** — Every department, course, student, session, and attendance record lives in relational storage (SQLite out of the box, PostgreSQL-ready).
- **Analytics & Shortage Alerts** — Course-filterable trend charts across sessions plus per-student attendance percentages flagging anyone below the 75% university requirement.
- **Official Exports & Print Registers** — One-click Excel-compatible UTF-8 CSV exports and print-ready Sharnbasva University attendance registers complete with Faculty & HoD signature blocks.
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

Open your browser at **`http://localhost:8080`** (or **`http://127.0.0.1:8080`**) and sign in to the Faculty Console:

| Role | Username | Password |
| --- | --- | --- |
| Demo Faculty (created by `seed_university`) | `faculty` | `SU@Faculty2026` |

> **Security note:** Change the default demo password before deploying to a live campus network (`python manage.py changepassword faculty`).

> **Port configuration:** The platform automatically matches the port you pass to `runserver`. You can also set the `PORT` environment variable (default `8080`).

### Windows Firewall (For Campus Wi-Fi Scanning)

If students on the same Wi-Fi cannot reach your machine, allow inbound TCP traffic on port `8080` in **Windows Defender Firewall → Advanced Settings → Inbound Rules → New Rule → Port → TCP 8080 → Allow the connection**.

---

## Key Routes

| Route | Access | Description |
| --- | --- | --- |
| `/login/` | Public | Branded Sharnbasva University faculty sign-in |
| `/` | Faculty | Live Faculty Command Center (QR station, KPIs, live roster, bulk actions) |
| `/projector/<session_id>/` | Faculty | Full-screen lecture hall projector view with rotating QR & audio chime |
| `/history/` | Faculty | Course-filterable session history, trend chart, exports & cleanup |
| `/roster/` | Faculty | Student & course management, CSV bulk import & 75% shortage warnings |
| `/roster/sample-csv/` | Faculty | Download template CSV for bulk student import |
| `/sessions/<session_id>/report/` | Faculty | Printable official Sharnbasva University attendance register |
| `/checkin/<token>/` | Public (Token) | Mobile-first student QR check-in page |
| `/receipt/<uuid>/` | Public (UUID) | Unguessable verified attendance confirmation receipt |
| `/my-attendance/` | Public | Student self-service lookup by USN (subject-wise % & eligibility) |
| `/admin/` | Staff | Branded Django administration console |

### Protected REST API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `POST` | `/api/sessions/start/` | Create and launch a new attendance session with optional auto-expiry |
| `GET` | `/api/sessions/<id>/state/` | Live JSON state (counts, roster, QR token, countdown) |
| `GET` | `/api/sessions/<id>/qr/` | Dynamic PNG QR image for the current rotating token |
| `POST` | `/api/sessions/<id>/rotate/` | Force immediate QR token rotation |
| `POST` | `/api/sessions/<id>/pin/regenerate/` | Immediately issue a new 4-digit classroom PIN |
| `POST` | `/api/sessions/<id>/toggle/` | Manually mark or unmark an enrolled student |
| `POST` | `/api/sessions/<id>/bulk/` | Bulk actions (`mark_all_present`, `clear_flags`, `clear_all`) |
| `POST` | `/api/sessions/<id>/end/` | Close an active session |
| `POST` | `/api/sessions/<id>/reopen/` | Reopen a closed session with a fresh QR token & 50-min window |
| `POST` | `/api/sessions/<id>/delete/` | Delete a session and its records |
| `GET` | `/api/sessions/<id>/export/` | Download Excel-safe UTF-8 CSV sheet |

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
