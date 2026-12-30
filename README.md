<div align="center">

<img src="docs/su-attendance-banner.jpg" alt="Real-Attend — Sharnbasva University Smart QR Attendance Platform" width="100%" />

# Real-Attend — Smart QR Attendance Platform

**Production-grade, anti-proxy classroom attendance platform built for Sharnbasva University, Kalaburagi.**

[![Python](https://img.shields.io/badge/Python-3.12+-0B2545?style=flat-square&logo=python&logoColor=DFA839)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2%20LTS-134074?style=flat-square&logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Docker](https://img.shields.io/badge/Linux%20Stack-Docker%20%7C%20Nginx%20%7C%20Postgres%20%7C%20Redis-0B2545?style=flat-square&logo=docker&logoColor=2496ED)](#linux--docker-compose-production-stack)
[![Security](https://img.shields.io/badge/Security-RBAC%20%7C%20HMAC%20QR%20%7C%20Anti--Proxy-0D7A5F?style=flat-square)](#security--anti-proxy-hardening)
[![Tests](https://img.shields.io/badge/Tests-64%2F64%20Passing-0D7A5F?style=flat-square)](#running-tests)
[![Institution](https://img.shields.io/badge/Institution-Sharnbasva%20University-C8962E?style=flat-square)](#)

[Overview](#how-it-works) &bull;
[Output Screenshots](#output-screenshots) &bull;
[System Design](#system-design-diagrams) &bull;
[Security](#security--anti-proxy-hardening) &bull;
[Quick Start](#quick-start) &bull;
[API Reference](#routes--api-reference)

</div>

---

## Overview

Traditional paper registers and static QR attendance apps break down in real classrooms — static links get forwarded over chat groups, in-memory lists vanish on server restart, unprotected dashboards let any student mark themselves present, and faculty lose valuable teaching time hunting proxies.

**Real-Attend** solves every one of those problems in a single, self-hostable Django platform designed for **Sharnbasva University, Kalaburagi**:

- **Dynamic Rotating QR Passes** — Tokens rotate every 15 / 20 / 30 / 60 seconds with a 12-second grace window so students mid-scan never fail while screenshots immediately expire.
- **Multi-Layer Anti-Proxy Engine** — Classroom 4-digit PIN (with brute-force lockout + one-click regeneration), signed `HttpOnly` browser cookie (`su_dev_id`), `localStorage` device fingerprint, User-Agent hash, strict cohort enrollment verification, and soft IP correlation alerts.
- **Protected Faculty Console (RBAC)** — Authenticated staff login (`/login/`), live 2.5s polling roster, search & filters, manual overrides with audit trail (`marked_by`), session auto-expiry windows, and bulk controls.
- **Lecture Hall Projector Mode** — High-contrast navy & gold full-screen display built for classroom projectors, with oversized QR code, countdown bar, live check-in ticker, Web Audio chime toggle, and `Esc` exit.
- **Analytics, Shortage Alerts & Exports** — Course-filterable attendance trend chart, `<75%` student shortage warnings, Excel-safe UTF-8 CSV exports (formula-injection protected), bulk CSV student import, and print-ready official Sharnbasva University registers with HoD & Faculty signature blocks.
- **Student Self-Service Portal** — Students can check subject-wise attendance percentage and exam eligibility anytime at `/my-attendance/`.

---

## Output Screenshots

> Captured directly from the running **Real-Attend** application with seeded Sharnbasva University data (`22CS51`, `SG23CSE001`–`SG23CSE180` USNs).

### 1. Faculty Sign In (`/login/`)
![Faculty Sign In](docs/screenshots/01-faculty-login.png)

### 2. Live Faculty Command Center (`/`)
![Live Faculty Dashboard](docs/screenshots/02-faculty-dashboard.png)

### 3. Lecture Hall Projector Mode (`/projector/<session_id>/`)
![Projector Mode](docs/screenshots/03-projector-mode.png)

### 4. History & Attendance Analytics (`/history/`)
![History and Analytics](docs/screenshots/04-history-analytics.png)

### 5. Student Roster, CSV Import & 75% Shortage Warnings (`/roster/`)
![Student Roster and Courses](docs/screenshots/05-roster-courses.png)

### 6. Student Self-Service Attendance Lookup (`/my-attendance/`)
![Student Self-Service Lookup](docs/screenshots/08-student-self-lookup.png)

### 7. Mobile Student Check-In & Verified Digital Receipt
<table>
  <tr>
    <th align="center">Mobile QR Check-In (<code>/checkin/&lt;token&gt;/</code>)</th>
    <th align="center">Verified UUID Receipt (<code>/receipt/&lt;uuid&gt;/</code>)</th>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/06-student-checkin-mobile.png" alt="Mobile Student Check-In" width="320" /></td>
    <td align="center"><img src="docs/screenshots/07-student-receipt-mobile.png" alt="Verified Attendance Receipt" width="320" /></td>
  </tr>
</table>

### 8. Retention Analytics, Alerts & System Diagnostics Console
![Retention Analytics Heatmap (Dark Mode)](docs/screenshots/11-analytics-dark-mode.png)
![System Diagnostics & Linux Production Posture](docs/screenshots/13-system-diagnostics.png)

### 9. v5 Production UI &amp; Verified Mobile Flows
> Verified via automated Playwright + `axe-core` QA across `375px`, `768px`, and `1440px` viewports in light and dark themes (`0` horizontal overflows, `0` critical/`0` serious accessibility violations). All captures redact credentials, raw QR tokens, PINs, and LAN IPs.

#### Grouped Faculty Console — Light &amp; Dark Mode
<table>
  <tr>
    <th align="center">Live Console (Light — 1440px)</th>
    <th align="center">Live Console (Dark — 1440px)</th>
  </tr>
  <tr>
    <td><img src="docs/screenshots/15-live-console-light.png" alt="Live Console Light Mode" /></td>
    <td><img src="docs/screenshots/16-live-console-dark.png" alt="Live Console Dark Mode" /></td>
  </tr>
</table>

#### Audience-Safe Projector Mode, History &amp; Leave/OD Approvals
![Projector Mode (Dark — short /scan/ address, zero tokens/LAN IPs/hints)](docs/screenshots/18-projector-v5-dark.png)
![Attendance History & Trends (No-roster exclusion + row overflow menus)](docs/screenshots/19-history-v5-light.png)
![Leave & OD Approvals (Required reject reason + AuditLog)](docs/screenshots/20-leave-approvals-v5.png)

#### Student Portal Hub
![Student Portal Hub](docs/screenshots/21-student-portal-v5.png)

#### Mobile-First Faculty &amp; Student Experience (`375px`)
<table>
  <tr>
    <th align="center">Faculty Bottom Bar</th>
    <th align="center">My Attendance (Light)</th>
    <th align="center">My Attendance (Dark)</th>
    <th align="center">Masked Receipt</th>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/17-live-console-mobile.png" alt="Mobile Faculty Console" width="210" /></td>
    <td align="center"><img src="docs/screenshots/22-my-attendance-mobile-light.png" alt="Student My Attendance Light" width="210" /></td>
    <td align="center"><img src="docs/screenshots/23-my-attendance-mobile-dark.png" alt="Student My Attendance Dark" width="210" /></td>
    <td align="center"><img src="docs/screenshots/24-receipt-masked-mobile.png" alt="Masked Verification Receipt" width="210" /></td>
  </tr>
</table>

---

## System Design Diagrams

### 1. High-Level System Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Layer"]
        F["Faculty Browser<br/>(Dashboard, History, Roster)"]
        P["Classroom Projector<br/>(Full-Screen Rotating QR)"]
        S["Student Smartphone<br/>(Wi-Fi QR Scan & Self-Lookup)"]
    end

    subgraph Security["Security & Middleware Layer"]
        MW["Django Security Middleware<br/>CSRF • X-Frame-Options: DENY • nosniff • SameSite=Lax"]
        AUTH["RBAC Auth Guard<br/>@staff_required / @api_staff_required"]
        RL["PIN Brute-Force Limiter<br/>(5 attempts -> 60s IP lockout)"]
    end

    subgraph App["Application Layer (Django 5.2 LTS)"]
        FV["FacultyView<br/>Sessions • Analytics • Reports • CSV Import/Export"]
        SV["StudentView<br/>Token Check-In • Anti-Proxy • UUID Receipts • Lookup"]
        QR["QR & Network Engine<br/>Dynamic PNG Generator • LAN IP & Port Resolver"]
    end

    subgraph Data["Persistence & State Layer"]
        DB[("Relational Database<br/>SQLite / PostgreSQL-ready")]
        CACHE[("Rate-Limit Cache<br/>LocMem / Redis-ready")]
    end

    F --> MW
    P --> MW
    S --> MW
    MW --> AUTH
    MW --> RL
    AUTH --> FV
    RL --> SV
    FV --> QR
    FV --> DB
    SV --> DB
    RL --> CACHE
    QR -.->|"Dynamic PNG + LAN URL"| P
```

### 2. End-to-End Attendance Check-In Sequence

```mermaid
sequenceDiagram
    actor Faculty
    participant Server as Django Server
    participant Projector as Projector View
    actor Student
    participant DB as Database

    Faculty->>Server: POST /api/sessions/start/ (Course, Room, Rotation, Auto-Expiry)
    Server->>DB: Create AttendanceSession (qr_token, 4-digit PIN, expires_at)
    Server-->>Projector: Live QR + PIN + Countdown Bar
    Note over Server,Projector: Token rotates every 15-60s (12s grace window)

    Student->>Server: Scan QR -> GET /checkin/<token>/
    Server->>DB: Verify session active, not expired, token valid
    Server-->>Student: Mobile Roster Search + PIN Input + Signed su_dev_id Cookie

    Student->>Server: POST USN + Classroom PIN + device_id
    Server->>Server: Check PIN rate-limit lockout
    Server->>DB: Validate cohort membership & PIN match
    Server->>DB: Check device_hash / cookie_hash / IP signals
    alt Proxy detected & strict lock enabled
        Server-->>Student: Reject submission (duplicate device)
    else Accepted (clean or soft-flagged)
        Server->>DB: Atomic insert AttendanceRecord (receipt_code UUID)
        Server-->>Student: Redirect -> /receipt/<uuid>/
        Projector->>Server: Poll GET /api/sessions/<id>/state/ (every 2s)
        Server-->>Projector: Updated count, % & live check-in chime
    end
```

### 3. Anti-Proxy Verification & Risk Decision Flow

```mermaid
flowchart TD
    A["Student submits USN + PIN"] --> B{"IP locked out?<br/>(>=5 failed PINs)"}
    B -- Yes --> X1["Block for 60s"]
    B -- No --> C{"Session active &<br/>not expired?"}
    C -- No --> X2["Reject: Closed / Expired"]
    C -- Yes --> D{"QR token valid?<br/>(current or 12s grace)"}
    D -- No --> X3["Reject: Scan latest QR"]
    D -- Yes --> E{"PIN correct?<br/>(if required)"}
    E -- No --> E1["Increment failure counter"] --> X4["Show remaining attempts"]
    E -- Yes --> F{"USN belongs to<br/>course cohort?"}
    F -- No --> X5["Reject: Not enrolled"]
    F -- Yes --> G{"Already marked<br/>in this session?"}
    G -- Yes --> R1["Return existing UUID receipt"]
    G -- No --> H{"Same device_hash OR<br/>signed HttpOnly cookie?"}
    H -- Yes --> I{"Strict block<br/>enabled?"}
    I -- Yes --> X6["Block duplicate device"]
    I -- No --> F1["Save + Flag Proxy Alert<br/>(Shared device/browser)"]
    H -- No --> J{">2 USNs from same<br/>non-loopback IP?"}
    J -- Yes --> F2["Save + Soft Flag<br/>(Shared IP warning)"]
    J -- No --> OK["Save Verified Record<br/>(Clean QR Check-In)"]
    F1 --> R2["Issue UUID Receipt"]
    F2 --> R2
    OK --> R2
```

### 4. Database Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    BRANCH ||--o{ STUDENT : enrolls
    YEAR ||--o{ STUDENT : classifies
    SECTION ||--o{ STUDENT : groups
    BRANCH ||--o{ COURSE : owns
    YEAR ||--o{ COURSE : schedules
    SECTION ||--o{ COURSE : targets
    COURSE ||--o{ ATTENDANCE_SESSION : hosts
    ATTENDANCE_SESSION ||--o{ ATTENDANCE_RECORD : logs
    STUDENT ||--o{ ATTENDANCE_RECORD : submits

    BRANCH {
        int id PK
        string code UK
        string name
    }
    YEAR {
        int id PK
        int year UK
    }
    SECTION {
        int id PK
        string section UK
    }
    STUDENT {
        string s_roll PK "USN"
        string s_fname
        string s_lname
        string email
        bool is_active
        datetime created_at
    }
    COURSE {
        int id PK
        string code UK
        string name
        string faculty_name
        int credits
    }
    ATTENDANCE_SESSION {
        uuid id PK
        string room
        datetime started_at
        datetime expires_at
        datetime ended_at
        bool is_active
        string qr_token UK
        string previous_qr_token
        int rotate_interval_sec
        string pin_code
        bool require_pin
        bool block_duplicate_device
        string created_by
    }
    ATTENDANCE_RECORD {
        int id PK
        uuid receipt_code UK
        datetime marked_at
        string method "qr | manual"
        string status "present | late"
        string marked_by
        string ip_address
        string device_hash
        string cookie_hash
        bool is_flagged
        string flag_reason
    }
```

---

## How It Works

1. **Faculty launches a session** from `/` after signing in at `/login/`. Choose course, lecture hall, QR rotation interval (`15s`–`60s` or static), auto-close window (`10`–`90` min), PIN requirement, and whether duplicate devices should be flagged or strictly blocked.
2. **Projector Mode displays the live pass** (`/projector/<session_id>/`). Students connected to campus Wi-Fi scan the high-contrast QR code, which automatically encodes the host's LAN IP and active port.
3. **Students check in in under 5 seconds** on mobile (`/checkin/<token>/`): search their USN/name, tap to select, enter the 4-digit classroom PIN, and receive a tamper-safe digital confirmation receipt (`/receipt/<uuid>/`).
4. **Real-time monitoring & anti-proxy review**: Newly verified check-ins stream into both the Faculty Console and Projector Mode automatically (optional sound chime on the projector). Any shared-device or shared-IP anomalies are highlighted for immediate faculty review.
5. **Reporting & student transparency**: Export Excel-safe CSV sheets, print official registers with Faculty & HoD signature lines, analyze subject-wise trends on `/history/`, import full rosters via CSV on `/roster/`, and let students track their own attendance at `/my-attendance/`.

---

## Security & Anti-Proxy Hardening

| Threat | Mitigation |
| --- | --- |
| Unauthorized faculty access | Staff-only RBAC on all views (`302` → `/login/`) and APIs (`401` / `403`) |
| Screenshot sharing in chat groups | Dynamic token rotation (15–60s) with 12-second grace window |
| 4-digit PIN brute forcing | Cache-backed rate limiter: 5 failed attempts → 60s IP lockout + PIN regeneration |
| `localStorage` wipe proxy bypass | Dual fingerprint: `localStorage` UUID + signed `HttpOnly` cookie (`su_dev_id`) |
| Cross-branch USN spoofing | Strict cohort check against `session.course.eligible_students()` |
| Receipt ID enumeration | Non-sequential UUID receipt URLs (`/receipt/<uuid>/`) |
| CSV formula injection (CWE-1236) | Prefix sanitization (`=`, `+`, `-`, `@`, `\t`, `\r`) on all CSV exports |
| Stored XSS in dynamic views | HTML escaping across all client-side JS templates |
| Concurrent double-tap crash | `transaction.atomic()` + `IntegrityError` fallback to existing receipt |
| Forgotten open sessions | Scheduled auto-expiry (`expires_at`) enforced on every request |
| Browser framing / MIME sniffing | `X-Frame-Options: DENY`, `nosniff`, `SameSite=Lax`, `same-origin` referrer |

---

## Linux & Docker Compose Production Stack

**Real-Attend** ships as a hardened, non-root containerized Linux stack ready for viva demos, campus servers, or cloud deployment:

```mermaid
flowchart LR
    U["Clients<br/>Faculty / Projector / Student"] --> N["Nginx 1.27 Alpine<br/>Rate Limit • Gzip • Headers"]
    N -->|/static/| ST[("Static Volume")]
    N --> W["Gunicorn + Django 5.2 LTS<br/>python:3.12-slim (UID 1001)"]
    W --> PG[("PostgreSQL 16 Alpine<br/>Persistent Volume")]
    W --> RD[("Redis 7 Alpine<br/>Lockouts & QR Cache")]
```

### Quick Start with Docker Compose (Recommended for Linux / Examiners)

```bash
cp .env.example .env
# Edit .env and set a strong DJANGO_SECRET_KEY and POSTGRES_PASSWORD
docker compose up -d --build
docker compose exec web python manage.py migrate
docker compose exec -e SEED_FACULTY_PASSWORD="..." -e SEED_ADMIN_PASSWORD="..." -e SEED_LECTURER_PASSWORD="..." web python manage.py seed_university
```

Or use the included **`Makefile`** shortcuts:

```bash
make up            # Build & launch Nginx + Gunicorn + Postgres 16 + Redis 7
make migrate       # Apply database migrations
make seed          # Seed Sharnbasva University SG23CSE001–180 dataset
make logs          # Tail web & nginx logs
make backup        # Timestamped pg_dump SQL backup
make down          # Stop containers
```

### Native Linux / macOS Launcher

```bash
chmod +x start_real_attend.sh
./start_real_attend.sh
```

> **Media Security Note:** `media/` is intentionally **not** aliased publicly in `nginx/nginx.conf` so uploaded medical leave certificates stay behind Django access controls.

---

## Quick Start (Local Development)

### 1. Clone the Repository

```bash
git clone https://github.com/ravichandraa0011/Real-Attend.git
cd Real-Attend
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Migrate & Seed Demo Data

```bash
python manage.py migrate
python manage.py seed_university
```

This creates **180 Sharnbasva University CSE students (`SG23CSE001`–`SG23CSE180`)** split cleanly into Section A (`001–060`), Section B (`061–120`), and Section C (`121–180`), along with 7 departments, 5 courses, 6 historical sessions, 1 active live session, and demo login accounts.

### 4. Start the Server

```bash
python manage.py runserver 0.0.0.0:8080
```

Open **`http://localhost:8080`** and sign in at `/login/`. To create the 3 non-superuser demo faculty accounts and linked student logins locally, run:

```bash
python manage.py create_demo_accounts
```

Generated credentials are written only to the gitignored `local_secrets/` directory (`local_secrets/DEMO_CREDENTIALS.md`).

> **Security note:** Never commit real passwords, `local_secrets/`, or `db.sqlite3` to version control. Always set production passwords via environment variables or `python manage.py changepassword <username>`.

### Windows Firewall (For Campus Wi-Fi Scanning)

To let smartphones on the same Wi-Fi scan and connect, allow inbound **TCP port `8080`** in **Windows Defender Firewall → Advanced Settings → Inbound Rules → New Rule → Port → TCP `8080` → Allow the connection**.

---

## Routes & API Reference

| Route | Access | Description |
| --- | --- | --- |
| `/login/` | Public | Branded Sharnbasva University faculty sign-in |
| `/` | Faculty | Live Faculty Command Center (QR station, KPIs, live roster, bulk actions) |
| `/projector/<session_id>/` | Faculty | Full-screen lecture hall projector view with rotating QR & audio chime |
| `/history/` | Faculty | Course-filterable session history, trend chart, exports & cleanup |
| `/roster/` | Faculty | Student & course management, CSV bulk import & 75% shortage warnings |
| `/roster/sample-csv/` | Faculty | Download template CSV for bulk student import |
| `/roster/export-shortage/` | Faculty | Export Excel-safe CSV of all students below 75% attendance |
| `/sessions/<session_id>/report/` | Faculty | Printable official Sharnbasva University attendance register |
| `/checkin/<token>/` | Public (Token) | Mobile-first student QR check-in page |
| `/receipt/<uuid>/` | Public (UUID) | Privacy-minimized confirmation receipt (`Course`, `Status`, `Recorded`, `Receipt Ref`; shows `Pending Faculty Review` when flagged) |
| `/student/` | Public | Student Portal Hub (3-step scan guide, live class banner & links) |
| `/student/login/` | Public | Student sign-in alias (also available at `/student-login/`) |
| `/student/register/` | Public | Self-service student registration with optional live camera photo |
| `/faculty/register/` | Public | Faculty registration form (queued as pending until superuser approval) |
| `/approvals/` | Superuser | Faculty registration approval queue with course assignment |
| `/analytics/` | Faculty | Risk tiers, Day×Time absenteeism heatmap, course benchmarks, advising log & proxy anomaly scores |
| `/alerts/` | Faculty | At-risk student outreach queue, SMS draft copy & email dispatch |
| `/system/` | Faculty | Live System Diagnostics, runtime telemetry, Security Control Matrix & Linux stack topology |
| `/my-attendance/` | Student Auth | Student self-service lookup by USN (subject-wise %, recovery math & eligibility) |
| `/api/backup/` | Superuser | Audited full JSON snapshot export (supports `?redact=1` for PII redaction) |
| `/admin/` | Staff | Branded Django administration console |

### Protected REST API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/api/health/` | Lightweight health & DB latency telemetry (public) |
| `POST` | `/api/sessions/start/` | Create and launch a new attendance session with optional auto-expiry |
| `GET` | `/api/sessions/<id>/state/` | Live JSON state with HTTP `ETag` (`304 Not Modified` when unchanged) |
| `GET` | `/api/sessions/<id>/qr/` | Cached dynamic PNG QR image (`~20x` faster on cache hit) |
| `POST` | `/api/sessions/<id>/rotate/` | Force immediate QR token rotation |
| `POST` | `/api/sessions/<id>/extend/` | Extend an active session window by 15 minutes |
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
Real-Attend/
├── QR_Attendance_System/      # Settings, env config, security headers, URL routing
├── FacultyView/               # Core models, seed command, RBAC, APIs & reports
│   ├── management/commands/   # `seed_university` demo data generator
│   ├── static/FacultyView/    # Design system CSS & generated QR fallback
│   └── templates/FacultyView/ # Login, console, projector, history, roster, report
├── StudentView/               # Token validation, anti-proxy engine & receipts
│   └── templates/StudentView/ # Mobile check-in, UUID receipt, self-lookup & status
├── templates/                 # Shared institutional base shell
├── docs/                      # Banner visual & captured application screenshots
│   └── screenshots/
├── manage.py
└── requirements.txt
```

---

## Environment Variables (Production)

| Variable | Default | Description |
| --- | --- | --- |
| `PORT` | `8080` | Default server port for QR URLs and CSRF origins |
| `DJANGO_SECRET_KEY` | dev key | Strong secret key for production deployments |
| `DJANGO_DEBUG` | `True` | Set to `False` in production (enables secure cookies & HSTS) |
| `DJANGO_ALLOWED_HOSTS` | local + LAN IP | Comma-separated extra hostnames/domains |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | local + LAN URL | Comma-separated HTTPS/custom origin URLs |

---

## Running Tests

```bash
python manage.py check
python manage.py test -v 2
```

Includes **35 automated security, integrity, retention, and DevOps tests** covering RBAC redirects/`401`/`403`, stateless HMAC token rotation + grace window, auto-expiry, cohort enforcement, shared-cache PIN brute-force lockout, signed-cookie + `localStorage` proxy detection, pending-flag exclusion from percentages, GPS accuracy/fail-closed geofencing, immutable `AuditLog`, course ownership enforcement, open-redirect & `X-Forwarded-For` spoofing defenses, exact integer recovery math (`T = 1..200`), retention analytics/heatmaps, alerts queue, session cloning, and `/system/` diagnostics posture.

### One-Click Launchers & Cloud Deploy

- **Linux / Docker Stack:** `docker compose up -d --build` (or `make up`) launches Nginx 1.27 Alpine + non-root Gunicorn/Django 5.2 LTS + PostgreSQL 16 Alpine + Redis 7 Alpine.
- **Native Linux / macOS:** `./start_real_attend.sh`.
- **Windows Demo Day:** Double-click `start_real_attend.bat` to apply migrations, open `http://127.0.0.1:8080/`, and launch the server.
- **Cloud Deployment:** Ready-to-deploy `Procfile`, `render.yaml`, `requirements.prod.txt`, `.github/workflows/ci.yml`, and `.env.example` included at the repository root.
- **Security Middleware:** `ContentSecurityPolicyMiddleware` enforces `script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `form-action 'self'`, while preserving `default-src 'none'; sandbox` on protected media responses.
- **Pending Flag Controls:** Faculty can individually **Confirm** or **Reject** (mandatory reason logged to immutable `AuditLog`) any flagged pending check-in.
- **Password Rotation Utility:** `python manage.py rotate_student_passwords --confirm` rotates all linked student logins to random 10-character unambiguous passwords saved strictly to gitignored `local_secrets/student_credentials.csv`.
- **Production Academic Core:** `AcademicTerm`, per-course `min_percent`, weekly `TimetableSlot`, and `Holiday` calendar at `/schedule/`.
- **Account Self-Service:** Branded token-based `/password-reset/` flow compatible with console dev email and production SMTP.
- **Official Server-Side Exports:** Styled Excel (`.xlsx` via `openpyxl`) and paginated A4 PDF registers (`.pdf` via `reportlab`) with ownership checks & `AuditLog` trails.
- **Observability:** Structured stdout `LOGGING` + staff-only deep readiness probe at `/api/health/ready/` (DB + cache).
- **Automated Tests:** **`57/57`** passing via `python manage.py test`.

---

## UI/UX & Accessibility Audit Summary (Before vs After)

Measured with Playwright + `axe-core` v4.10.2 across `375px` & `1440px` viewports in both light and dark themes (`tests/e2e_playwright.py`):

| Check | Before (Phase 0) | After (Phase 6) |
| --- | --- | --- |
| `axe-core` critical violations | 3 (`audit` select label, `dashboard`/`history` `tablist`) | **0** |
| `axe-core` serious violations | Multiple (`aria-dialog-name`, `nested-interactive`, `scrollable-region-focusable`, contrast) | **0** |
| Horizontal overflow at `375px` | `projector` `+167px`, `history` `+153px`, `roster` `+301px` | **0 px** across all routes |
| Mobile `< 44×44px` tap targets | Multiple (`checkin` radios, `login` password toggle, nav buttons) | **>= 44px** on touch/mobile controls |
| Light-mode gold text contrast | `#C8962E` (`2.67:1` — fail AA) | `#8A6212` (`5.47:1` — pass AA) |
| Projector QR rotation swap | Blur/opacity `.refreshing` crossfade (`complete=False` mid-swap) | Preload via `new Image()`, swap strictly on `onload` (9/9 frames `opacity: 1`, `filter: none`) |
| Classroom privacy & feedback | Named check-in chips on projector | Anonymous **"The Room Fills Up"** grid + student **Recovery Path** + 4-step **First-Run Checklist** |
| Inline `<script>` / `on*=` handlers | 16 inline `<script>` blocks, 9 inline `on*=` attributes | **0** (all externalized; **0** CSP violations under `script-src 'self'`) |
| Web font loading | External Google Fonts CDN | Self-hosted Latin variable `.woff2` (`58 KB`, `font-display: swap`) |
| Print registers (`/report/`, `/notice/`) | Generic print styles | True `@page { size: A4; margin: 14mm; }` verified via Chrome PDF export |
| Keyboard-only E2E flows | Untested | Student check-in → `/receipt/` & Leave/OD → `LV-` ref ID **both pass** |

Screenshots & raw results: `docs/ui-audit/before/`, `docs/ui-audit/after/`, and `docs/ui-audit/after/phase6_results.json`.

---

## Maintainer

Built and maintained for **Sharnbasva University, Kalaburagi, Karnataka**.
Repository: [github.com/ravichandraa0011/Real-Attend](https://github.com/ravichandraa0011/Real-Attend)
