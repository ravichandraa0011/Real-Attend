# Real-Attend — Complete Project Documentation

**Sharnbasva University, Kalaburagi, Karnataka**  
**Smart Anti-Proxy QR Attendance & Academic Intelligence Platform**  
**Repository:** [https://github.com/ravichandraa0011/Real-Attend](https://github.com/ravichandraa0011/Real-Attend)

---

## Table of Contents

1. [Project Abstract & Problem Statement](#1-project-abstract--problem-statement)
2. [Technology Stack](#2-technology-stack)
3. [Complete Feature Matrix](#3-complete-feature-matrix)
4. [How the System Works (Step-by-Step)](#4-how-the-system-works-step-by-step)
5. [System Design Diagrams (Mermaid)](#5-system-design-diagrams-mermaid)
6. [Database Schema & Entity Reference](#6-database-schema--entity-reference)
7. [Anti-Proxy & Security Architecture](#7-anti-proxy--security-architecture)
8. [Mathematical Algorithms & Formulas](#8-mathematical-algorithms--formulas)
9. [Complete Routes & REST API Reference](#9-complete-routes--rest-api-reference)
10. [Complete Project Directory & File Reference](#10-complete-project-directory--file-reference)
11. [Seeded Data & All Login Credentials](#11-seeded-data--all-login-credentials)
12. [Performance Engineering & Measured Benchmarks](#12-performance-engineering--measured-benchmarks)
13. [Automated Testing Suite (21 Tests)](#13-automated-testing-suite-21-tests)
14. [Setup, Local Demo & Cloud Deployment Guide](#14-setup-local-demo--cloud-deployment-guide)
15. [Environment Variables Reference](#15-environment-variables-reference)
16. [Semester Exam Viva Q&A Bank](#16-semester-exam-viva-qa-bank)
17. [Honest Limitations & Future Roadmap](#17-honest-limitations--future-roadmap)
18. [Git Release History](#18-git-release-history)

---

## 1. Project Abstract & Problem Statement

### The Problem
Traditional classroom attendance systems suffer from five critical real-world failures:
1. **Paper registers** consume 5–10 minutes per lecture, are error-prone to transcribe, and delay shortage identification until exam week.
2. **Static QR attendance tools** allow students to screenshot the QR code and share it over messaging groups so absent friends can mark attendance from outside campus.
3. **In-memory prototypes** lose all attendance records when the server restarts or crashes.
4. **Unprotected dashboards** let students open the faculty URL directly to mark themselves present, tamper with rosters, or download student data.
5. **No recovery intelligence or OD handling** — students cannot tell how many consecutive classes they need to recover to 75%, and medical/hackathon On-Duty requests require manual paper chasing.

### The Solution: Real-Attend
**Real-Attend** is a full-stack, self-hostable, production-hardened Django platform built for **Sharnbasva University, Kalaburagi**. It combines dynamic rotating QR codes, classroom 4-digit PIN verification with brute-force lockout, dual-layer shared-device detection (`localStorage` + signed `HttpOnly` cookie), optional GPS classroom geofencing (Haversine radius), an installable Progressive Web App (PWA) with an in-browser camera QR scanner, a Leave/OD approval workflow, predictive 75% recovery math, printable official shortage notices, a global `Ctrl+K` command palette, and an immutable institutional audit log.

---

## 2. Technology Stack

| Layer | Technology | Purpose |
| --- | --- | --- |
| **Backend Framework** | Python 3.11+ / Django 4.2–5.2 | MVC/MVT web framework, ORM, auth/RBAC, CSRF, security middleware |
| **Database** | SQLite (dev) / PostgreSQL-ready | Indexed relational persistence (`0001`–`0003` migrations) |
| **Caching / Rate Limit** | Django `LocMemCache` (Redis-ready) | PIN brute-force lockouts, QR PNG cache, LAN IP cache |
| **QR Generation** | `qrcode` + `Pillow` | Dynamic high-contrast PNG QR generation with 120s cache |
| **Frontend UI** | Semantic HTML5, custom CSS3 design system (`su_platform.css`), Vanilla JS | Fast zero-bundle UI with `Plus Jakarta Sans` & `JetBrains Mono` |
| **Camera Scanner** | Native Web `BarcodeDetector` + `getUserMedia` | In-browser QR scanner (`/scan/`) with URL paste fallback |
| **PWA** | Web App Manifest (`/manifest.webmanifest`) + Service Worker (`/sw.js`) | Installable app experience on Android, iOS, and Desktop |
| **Geolocation** | Browser Geolocation API + server-side Haversine formula | Optional classroom radius verification in meters |
| **Production Serving** | `gunicorn` + `whitenoise` (`render.yaml`, `Procfile`) | Cloud deployment with compressed static assets & HTTPS headers |
| **Testing** | Django `TestCase` (`FacultyView/tests.py`) | 21 automated security, math, API, and workflow tests |

---

## 3. Complete Feature Matrix

### Faculty & Administration
- **Role-Based Authentication (`/login/`)**: Protected staff console (`302` redirect to login for pages, `401` for unauthenticated APIs, `403` for non-staff users).
- **Live Attendance Command Center (`/`)**:
  - Course/room session launcher with QR rotation (`15s` / `20s` / `30s` / `60s` / Static), auto-expiry window (`10` / `20` / `50` / `90` min / Manual), PIN toggle, strict device lock toggle, and optional **GPS Classroom Geofence**.
  - Live polling every `2.5s` using **HTTP `ETag` (`304 Not Modified`)** and auto-pausing when the tab is hidden (`document.hidden`).
  - Dynamic QR station with SVG circular countdown ring, **Rotate Now**, **Regenerate PIN (`↻`)**, **`+15m` Extend Session**, **Copy URL**, **Download QR PNG**, and **End / Reopen Session**.
  - Live roster search (USN/name), filter pills (`All`, `Present`, `Absent`, `Flagged`), one-click **Mark Present / Unmark**, **Mark Late**, and bulk actions (`Mark All Present`, `Clear Flags`, `Reset`).
  - Instant keyboard shortcuts: `/` (search), `R` (rotate QR), `P` (projector), `N` (new session), `Ctrl+K` / `Cmd+K` (global command palette), `Esc` (close modal).
- **Full-Screen Lecture Hall Projector Mode (`/projector/<session_id>/`)**: High-contrast navy & gold display readable across large classrooms, oversized QR code, countdown bar, gigantic 4-digit PIN, live check-in ticker chips, Web Audio chime toggle, fullscreen button, and `Esc` exit.
- **History & Analytics (`/history/`)**: Course-filterable session log, attendance trend bar chart (gold highlights `<75%`), average rate, total proxy flags, one-click open/export/print/delete — powered by **constant 5 SQL queries** (zero N+1).
- **Student Roster & Course Manager (`/roster/`)**:
  - Branch, Year, and **Section (`A`/`B`/`C`)** filters + live text search.
  - Cohort-accurate overall attendance percentages with `<75%` **Shortage** warnings.
  - **Add Student**, **Edit Student** (pre-filled modal), **Remove Student**, **Add Course**, **Delete Course**.
  - **Bulk CSV Import** (`max 2 MB`, UTF-8 validated) + **Download Sample CSV** (`/roster/sample-csv/`).
  - **Export Shortage CSV** (`/roster/export-shortage/`) — Excel-safe UTF-8 export of only `<75%` students.
  - **Superuser JSON Backup** (`/api/backup/json/`) — full institutional snapshot.
- **Printable Official Register (`/sessions/<session_id>/report/`)**: Print-optimized Sharnbasva University attendance sheet with Faculty and HoD signature blocks and short UUID reference (`SU-XXXXXXXX`).
- **Printable Shortage Notice Letter (`/students/<USN>/notice/`)**: Official addressed notice/eligibility certificate with subject-wise table, exact consecutive classes needed to reach 75% (or safe buffer), and Coordinator / HoD / Parent signature blocks.
- **Leave & On-Duty Approval Queue (`/leaves/`)**: Approve/reject Medical, Hackathon/Event OD, Sports/NSS/NCC OD, and Personal requests. Approving a session-linked request automatically creates an **`Approved OD/Leave` (`excused`)** record.
- **Immutable Institutional Audit Log (`/audit/`)**: Filterable trail recording `actor`, `action`, `target`, `details`, `ip_address`, and `timestamp` for sensitive faculty actions.
- **Global `Ctrl+K` Command Palette (`/api/command-search/`)**: Instant jump to any of the 180 students, courses, or faculty pages/actions.
- **Branded Django Admin (`/admin/`)**: Sharnbasva University styled model management.

### Student Experience
- **Mobile-First QR Check-In (`/checkin/<token>/`)**: Unmarked students sorted first (`X left • Y in`), instant USN/name search, tap-to-select radio cards, 4-digit PIN entry, automatic GPS capture when geofencing is enabled, and dual-layer device fingerprinting.
- **In-Browser Camera QR Scanner (`/scan/`)**: Native `BarcodeDetector` live camera scanner with gold reticle and manual URL paste fallback.
- **Verified UUID Digital Receipt (`/receipt/<uuid>/`)**: Non-enumerable confirmation receipt showing privacy-minimized fields only: `Course`, `Status`, `Recorded` timestamp, and short reference ID (`SU-XXXXXXXX`). (Student name, USN, and room are intentionally omitted to limit exposure if a receipt link is shared.)
- **Self-Service Attendance Lookup (`/my-attendance/`)**: Authenticated student portal (redirecting anonymous visitors to `/student-login/`) showing overall & subject-wise %, plus a visual **Recovery Path** track with exact classes needed to reach 75% or safe buffer count.
- **Leave / OD Request Portal (`/leave/`)**: Authenticated mobile-first student submission form with category descriptions, file upload progress bar, medical document enforcement, and confirmation reference ID (`LV-XXXXXXXX`).
- **Installable PWA**: Works seamlessly from the home screen on Android, iOS, and Desktop.

---

## 4. How the System Works (Step-by-Step)

### Faculty Session Lifecycle
1. Faculty signs in at `/login/` (authenticated Django staff session cookie with `HttpOnly`, `SameSite=Lax`, 8-hour TTL).
2. Faculty launches a session from `/` (or resumes the live `22CS51` demo session).
3. The server creates an `AttendanceSession` row with:
   - UUID primary key `id`
   - Cryptographic `qr_token` (`secrets.token_urlsafe(12)`)
   - Random 4-digit `pin_code` (`secrets.randbelow(9000) + 1000`)
   - Scheduled `expires_at` (`started_at + duration_minutes`)
   - Optional GPS coordinates (`latitude`, `longitude`, `geofence_radius_m`, `enforce_geofence`)
4. The QR URL resolves from `PUBLIC_BASE_URL` over **HTTPS** in cloud production (never the container IP). In local development (`DJANGO_DEBUG=True`), it uses the host's LAN IPv4 address (cached 60s) and active server port (default `8080`):
   ```text
   Production: https://<PUBLIC_BASE_URL>/checkin/<qr_token>/
   Local dev:  http://<LAN_IP>:8080/checkin/<qr_token>/
   ```
5. Every `15`–`60` seconds, the server rotates `qr_token` → moves the old token into `previous_qr_token` with a **12-second grace window** so students already tapping Submit right as the QR refreshes never fail.
6. The Faculty Dashboard & Projector poll `/api/sessions/<id>/state/` using `If-None-Match` (`ETag`). Unchanged state returns **`HTTP 304` (0 bytes)**.

### Student Check-In & Verification Pipeline
When a student scans the QR code and submits `/checkin/<token>/`, the server runs **8 ordered checks**:
1. **Session Exists?** Invalid token → `404` status page.
2. **Auto-Expiry & Active?** Past `expires_at` → auto-closes session and shows *"Session has ended"*.
3. **Token Valid?** Must match `qr_token` OR `previous_qr_token` within `QR_GRACE_SECONDS` (12s).
4. **PIN Brute-Force Lockout?** If `(session_id, ip_address)` has `>= 5` failed PIN attempts → locked for `60s`.
5. **PIN Match?** Wrong PIN increments failure counter and displays remaining attempts.
6. **Cohort Membership?** `student` must exist in `session.course.eligible_students()` (blocks cross-branch/year spoofing).
7. **Idempotent Duplicate Check?** Already marked in this session → safely redirects to existing UUID receipt.
8. **Multi-Signal Anti-Proxy & Geofence Evaluation**:
   - Checks `device_hash = SHA256(localStorage_uid + "|" + User-Agent)[:32]`
   - Checks `cookie_hash = SHA256(signed_HttpOnly_su_dev_id)[:32]`
   - Checks soft IP correlation (`> 2` distinct USNs from the same non-loopback IP)
   - Checks Haversine GPS distance against `geofence_radius_m` (when `enable_geofence=True`)
   - Either **strictly blocks** (if enabled) or **saves + flags** with exact human-readable `flag_reason`.
   - Wraps insert in `transaction.atomic()` to survive simultaneous double-taps cleanly, marks `late` if `> 15 min` after `started_at`, and redirects to `/receipt/<receipt_code>/`.

---

## 5. System Design Diagrams (Mermaid)

### 5.1 High-Level System Architecture

```mermaid
flowchart TB
    subgraph Clients["Client Layer"]
        F["Faculty Browser<br/>(Dashboard, History, Roster, Leaves, Audit)"]
        P["Classroom Projector<br/>(Full-Screen Rotating QR + PIN)"]
        S["Student Mobile / PWA<br/>(Scan, Check-In, Lookup, Leave Request)"]
    end

    subgraph Security["Security & Middleware Layer"]
        MW["Django Security & WhiteNoise Middleware<br/>CSRF • X-Frame-Options: DENY • nosniff • SameSite=Lax"]
        AUTH["RBAC Guard<br/>@staff_required / @api_staff_required"]
        RL["PIN Brute-Force Limiter<br/>(5 attempts -> 60s IP lockout)"]
    end

    subgraph App["Application Layer (Django 4.2+)"]
        FV["FacultyView<br/>Sessions • ETag Polling • Reports • Notices • Leaves • Audit • Ctrl+K"]
        SV["StudentView<br/>Token Check-In • Anti-Proxy • GPS Geofence • Scanner • UUID Receipts"]
        QR["QR & Network Engine<br/>Cached PNG Generator (120s) • Cached LAN IP Resolver (60s)"]
    end

    subgraph Data["Persistence & Cache Layer"]
        DB[("Relational Database<br/>SQLite / PostgreSQL-ready (Indexed)")]
        CACHE[("Django Cache<br/>LocMem / Redis-ready")]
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
    QR --> CACHE
```

### 5.2 End-to-End Check-In Sequence Diagram

```mermaid
sequenceDiagram
    actor Faculty
    participant Server as Django Server
    participant Projector as Projector Mode
    actor Student
    participant DB as Database

    Faculty->>Server: POST /api/sessions/start/ (Course, Room, Rotation, Expiry, Optional GPS)
    Server->>DB: Create AttendanceSession + AuditLog
    Server-->>Projector: Rotating QR PNG + 4-Digit PIN + Countdown
    Student->>Server: Scan QR -> GET /checkin/<token>/
    Server->>DB: Verify active, not expired, valid token
    Server-->>Student: Unmarked-first Roster + PIN + Signed su_dev_id Cookie
    Student->>Server: POST USN + PIN + device_id + optional GPS lat/lon
    Server->>Server: Rate-limit check -> PIN check -> Cohort check
    Server->>DB: Check device_hash / cookie_hash / IP / Haversine distance
    alt Blocked (Strict Device Lock or Outside GPS Radius)
        Server-->>Student: Reject with clear actionable error
    else Accepted (Clean or Soft-Flagged)
        Server->>DB: Atomic insert AttendanceRecord (receipt_code UUID)
        Server-->>Student: Redirect -> /receipt/<uuid>/
        Projector->>Server: Poll /api/sessions/<id>/state/ (ETag)
        Server-->>Projector: 200 JSON (updated count, %, chime) or 304 (0 bytes)
    end
```

### 5.3 Anti-Proxy & Geofence Decision Flow

```mermaid
flowchart TD
    A["POST /checkin/token/"] --> B{"IP locked out?<br/>(>=5 wrong PINs)"}
    B -- Yes --> X1["Block 60s"]
    B -- No --> C{"Session active &<br/>not expired?"}
    C -- No --> X2["Closed / Expired"]
    C -- Yes --> D{"Valid QR token?<br/>(current or 12s grace)"}
    D -- No --> X3["Scan latest QR"]
    D -- Yes --> E{"Correct PIN?"}
    E -- No --> E1["Log failure"] --> X4["Remaining attempts"]
    E -- Yes --> F{"Enrolled in cohort?"}
    F -- No --> X5["Reject: Wrong section"]
    F -- Yes --> G{"Already marked?"}
    G -- Yes --> R1["Existing UUID receipt"]
    G -- No --> H{"Geofence enabled &<br/>outside radius?"}
    H -- "Yes (Strict)" --> X6["Block: Outside classroom"]
    H -- "Yes (Flag)" --> F0["Append GPS flag"]
    H -- No --> I{"Same device_hash OR<br/>signed cookie_hash?"}
    F0 --> I
    I -- "Yes (Strict)" --> X7["Block duplicate device"]
    I -- "Yes (Flag)" --> F1["Flag: Shared device"]
    I -- No --> J{">2 USNs from same<br/>non-loopback IP?"}
    J -- Yes --> F2["Soft-flag: Shared IP"]
    J -- No --> OK["Clean QR Record"]
    F1 --> R2["Save + UUID Receipt"]
    F2 --> R2
    OK --> R2
```

### 5.4 Complete Database ER Diagram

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
    STUDENT ||--o{ LEAVE_REQUEST : files
    ATTENDANCE_SESSION ||--o{ LEAVE_REQUEST : covers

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
        bool is_active "indexed"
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
        datetime started_at "indexed"
        datetime expires_at
        datetime ended_at
        bool is_active "indexed"
        string created_by
        string qr_token UK
        string previous_qr_token
        int rotate_interval_sec
        string pin_code
        bool require_pin
        bool block_duplicate_device
        bool enable_geofence
        float latitude
        float longitude
        int geofence_radius_m
        bool enforce_geofence
    }
    ATTENDANCE_RECORD {
        int id PK
        uuid receipt_code UK
        datetime marked_at "indexed"
        string method "qr | manual"
        string status "present | late | excused"
        string marked_by
        string ip_address
        float distance_m
        string device_hash "indexed"
        string cookie_hash "indexed"
        bool is_flagged "indexed"
        string flag_reason
    }
    LEAVE_REQUEST {
        int id PK
        date leave_date
        string category "medical | od_event | od_sports | personal"
        string reason
        string status "pending | approved | rejected"
        string reviewed_by
        datetime created_at
    }
    AUDIT_LOG {
        int id PK
        string actor "indexed"
        string action "indexed"
        string target
        string details
        string ip_address
        datetime created_at "indexed"
    }
```

---

## 6. Database Schema & Entity Reference

Defined in `FacultyView/models.py` across 3 migrations:
- `0001_initial.py`: Core tables (`Branch`, `Year`, `Section`, `Student`, `Course`, `AttendanceSession`, `AttendanceRecord`).
- `0002_alter_attendancerecord_cookie_hash_and_more.py`: Performance indexes on `is_active`, `started_at`, `marked_at`, `device_hash`, `cookie_hash`, `is_flagged`.
- `0003_auditlog_attendancerecord_distance_m_and_more.py`: `AuditLog`, `LeaveRequest`, `AttendanceRecord.distance_m`, `excused` status choice, and GPS geofence fields on `AttendanceSession`.

Constraints:
- `AttendanceRecord` enforces `unique_together = ("session", "student")` preventing duplicate attendance entries at the DB engine level.
- `Student.s_roll` is the primary key (USN), validated by `^[A-Z0-9][A-Z0-9_-]{2,23}$`.

---

## 7. Anti-Proxy & Security Architecture

| Threat / Attack Vector | Defense Implemented |
| --- | --- |
| Unauthorized access to faculty console / APIs | RBAC via `@staff_required` (`302` → `/login/`) and `@api_staff_required` (`401` / `403`) |
| Shared QR screenshot on WhatsApp / Telegram | Rotating `qr_token` (`15–60s`) with 12s grace window |
| 4-digit PIN brute-force scripting | Cache-backed rate limiter: 5 failed tries → 60s lockout per `(session, IP)` + instant PIN regen |
| Same-phone proxy (marking a friend) | SHA-256 `device_hash` (`localStorage` UUID + `User-Agent`) |
| Clearing `localStorage` to bypass detection | Signed `HttpOnly` cookie (`su_dev_id`, salted HMAC) hashed as `cookie_hash` |
| Shared hotspot / room-mate proxy | Soft IP correlation warning when `> 2` distinct USNs share a non-loopback IP |
| Remote check-in from hostel / canteen | Optional GPS Haversine classroom radius (`50m` / `100m` / `200m`), flag or strict block |
| Cross-branch / cross-section USN spoofing | Strict check against `session.course.eligible_students()` |
| Sequential receipt ID enumeration | Unguessable UUID URLs (`/receipt/<uuid>/`), displayed as `SU-XXXXXXXX` |
| CSV formula injection (CWE-1236) | `csv_safe()` prefixes leading `=`, `+`, `-`, `@`, `\t`, `\r` with `'` |
| Stored XSS in live dashboards & charts | `escapeHtml()` on every dynamic JS string |
| Double-tap race condition | `transaction.atomic()` + `IntegrityError` fallback to existing receipt |
| Forgotten open sessions | Scheduled `expires_at` auto-closure enforced on every read/scan |
| Clickjacking & MIME sniffing | `X-Frame-Options: DENY`, `nosniff`, `SameSite=Lax`, `same-origin` referrer |
| Production HTTPS hardening | Conditional `WhiteNoise`, `CompressedManifestStaticFilesStorage`, `HSTS` + preload, `SECURE_PROXY_SSL_HEADER` |
| Accountability for manual edits | `marked_by` field + immutable `AuditLog` table |

---

## 8. Mathematical Algorithms & Formulas

### 8.1 Haversine Great-Circle Distance (GPS Geofencing)
Implemented in `FacultyView/utils.py` (`haversine_meters`):

$$a = \sin^2\!\left(\frac{\Delta\phi}{2}\right) + \cos(\phi_1)\cos(\phi_2)\sin^2\!\left(\frac{\Delta\lambda}{2}\right)$$

$$d = 2R \cdot \text{atan2}\!\left(\sqrt{a},\ \sqrt{1-a}\right), \quad R = 6{,}371{,}000\text{ m}$$

### 8.2 Predictive 75% Attendance Recovery & Safe Buffer
Implemented in `FacultyView/utils.py` (`attendance_recovery_plan`), where $A$ = attended classes, $T$ = total classes held, $t = 0.75$:

- **If below 75%** — consecutive classes required ($K$):
  $$K = \left\lceil \frac{t \cdot T - A}{1 - t} \right\rceil$$
  *Example:* `5/10` (`50%`) → $K = \lceil (7.5 - 5)/0.25 \rceil = 10$ (`15/20 = 75%`).

- **If at or above 75%** — safe classes skippable ($B$):
  $$B = \left\lfloor \frac{A}{t} - T \right\rfloor$$
  *Example:* `9/10` (`90%`) → $B = \lfloor 9/0.75 - 10 \rfloor = 2$ (`9/12 = 75%`).

---

## 9. Complete Routes & REST API Reference

### Page Routes
| Route | Access | Purpose |
| --- | --- | --- |
| `/login/` | Public | Faculty sign-in page |
| `/logout/` | POST | Ends faculty session |
| `/` | Faculty | Live Command Center |
| `/projector/<uuid:session_id>/` | Faculty | Full-screen lecture hall projector mode |
| `/history/` | Faculty | Course-filterable trends & session history |
| `/roster/` | Faculty | Student/course CRUD, CSV import, section filter |
| `/roster/sample-csv/` | Faculty | Download CSV import template |
| `/roster/export-shortage/` | Faculty | Export `<75%` shortage CSV |
| `/analytics/` | Faculty | Retention analytics, risk segmentation, heatmap & advising log |
| `/alerts/` | Faculty | Automated shortage outreach queue with confirmation modal |
| `/system/` | Faculty | Live runtime telemetry, security posture & Linux stack diagnostics |
| `/leaves/` | Faculty | Leave / OD approval queue |
| `/audit/` | Faculty | Immutable institutional audit log |
| `/students/<USN>/notice/` | Faculty | Printable A4 shortage notice / eligibility letter |
| `/sessions/<uuid:session_id>/report/` | Faculty | Printable A4 official attendance register |
| `/student-login/` | Public | Student sign-in portal (also aliased at `/student/login/`) |
| `/student/` | Public | Student Portal Hub (scan guide, live class banner, portal links) |
| `/student/register/` | Public | Self-service student registration with optional browser camera photo |
| `/faculty/register/` | Public | Faculty registration form queued for superuser approval |
| `/approvals/` | Superuser | HoD/Admin approval queue for pending faculty registrations |
| `/checkin/<token>/` | Public | Mobile QR check-in page (PIN + optional GPS + optional live photo) |
| `/receipt/<uuid:receipt_code>/` | Public | Privacy-minimized UUID attendance receipt (`Course`, `Status` — showing `Pending Faculty Review` when `status == "pending"`, `Recorded` timestamp, and `Receipt Ref` `SU-XXXXXXXX`) |
| `/my-attendance/` | Student / Faculty | Authenticated self-lookup + Recovery Path visualization |
| `/scan/` | Public | In-browser camera QR scanner (same-origin `/checkin/` guard) |
| `/leave/` | Student / Faculty | Authenticated Leave / OD submission form with progress & reference ID |
| `/manifest.webmanifest` | Public | PWA web app manifest |
| `/sw.js` | Public | PWA service worker |
| `/admin/` | Staff | Branded Django administration |

### API Endpoints
| Method | Endpoint | Auth | Purpose |
| --- | --- | --- | --- |
| `GET` | `/api/health/` | Public | DB latency ms, active sessions & students JSON |
| `GET` | `/api/command-search/?q=` | Faculty | `Ctrl+K` command palette live search |
| `GET` | `/api/backup/json/` | Superuser | Full institutional JSON snapshot export |
| `POST` | `/api/sessions/start/` | Faculty | Create session (course, room, rotation, expiry, GPS) |
| `GET` | `/api/sessions/<id>/state/` | Faculty | Live JSON state with HTTP `ETag` (`304`) |
| `GET` | `/api/sessions/<id>/qr/` | Faculty | Cached dynamic PNG QR code (`120s` TTL) |
| `POST` | `/api/sessions/<id>/rotate/` | Faculty | Force immediate QR token rotation |
| `POST` | `/api/sessions/<id>/extend/` | Faculty | Extend active session by `+15` minutes |
| `POST` | `/api/sessions/<id>/pin/regenerate/` | Faculty | Issue a new 4-digit classroom PIN |
| `POST` | `/api/sessions/<id>/toggle/` | Faculty | Toggle or explicitly set `present` / `late` / `absent` |
| `POST` | `/api/sessions/<id>/bulk/` | Faculty | `mark_all_present`, `clear_flags`, `clear_all` |
| `POST` | `/api/sessions/<id>/end/` | Faculty | Close active session |
| `POST` | `/api/sessions/<id>/reopen/` | Faculty | Reopen closed session with fresh token & 50-min window |
| `POST` | `/api/sessions/<id>/delete/` | Faculty | Delete session and its records |
| `GET` | `/api/sessions/<id>/export/` | Faculty | Excel-safe UTF-8 CSV download |

---

## 10. Complete Project Directory & File Reference

```text
Real-Attend/
├── manage.py                                    # Django CLI entrypoint
├── requirements.txt                             # Local runtime deps (Django, qrcode, Pillow)
├── requirements.prod.txt                        # Cloud prod deps (gunicorn, whitenoise)
├── Procfile                                     # Gunicorn process definition
├── render.yaml                                  # One-click Render blueprint
├── .env.example                                 # Production environment template
├── .gitignore                                   # Clean Git ignore rules
├── start_real_attend.bat                        # Windows one-click exam demo launcher
├── README.md                                    # Repo overview, screenshots & Mermaid diagrams
├── PROJECT_DOCUMENTATION.md                     # This complete specification document
├── db.sqlite3                                   # Seeded SQLite database (180 students)
├── QR_Attendance_System/
│   ├── settings.py                              # Branding, security headers, WhiteNoise, cache, env config
│   ├── urls.py                                  # Root router + custom 403/404/500 handlers
│   ├── wsgi.py / asgi.py                        # WSGI & ASGI entrypoints
├── FacultyView/
│   ├── models.py                                # 9 relational models incl. LeaveRequest & AuditLog
│   ├── admin.py                                 # Branded Django admin registrations
│   ├── context_processors.py                    # Global Sharnbasva University branding context
│   ├── utils.py                                 # RBAC, LAN IP/QR caching, Haversine, recovery math, audit
│   ├── views.py                                 # Auth, dashboards, reports, notices, leaves, audit, APIs, PWA
│   ├── urls.py                                  # Faculty & API routes
│   ├── tests.py                                 # 21 automated security/math/feature tests
│   ├── management/commands/seed_university.py   # Seeds SG23CSE001-180, accounts, sessions, courses
│   ├── migrations/0001..0003                    # Schema, indexes, geofence/leave/audit migrations
│   ├── static/FacultyView/su_platform.css       # Full Sharnbasva University design system CSS
│   └── templates/FacultyView/                   # login, dashboard, projector, history, roster, report,
│                                                # leaves, audit, shortage_notice
├── StudentView/
│   ├── views.py                                 # Token check-in, anti-proxy, GPS, scanner, leave, lookup
│   ├── urls.py                                  # Student routes
│   └── templates/StudentView/                   # checkin, receipt, status, my_attendance, scanner, leave_submit
├── templates/
│   └── base.html                                # Institutional shell, favicon, PWA SW, Ctrl+K palette
└── docs/
    ├── su-attendance-banner.jpg                 # Repository hero banner
    └── screenshots/01..08-*.png                 # 8 real Chrome-captured app screenshots
```

---

## 11. Seeded Data & All Login Credentials

### User Accounts
Run `python manage.py create_demo_accounts`; see gitignored `local_secrets/` (`local_secrets/DEMO_CREDENTIALS.md`) for generated local passwords. No real passwords are stored in source control.

- **3 Demo Faculty Accounts** (`hod.cse`, `prof.rajeshwari`, `prof.kavitha`): all provisioned with `is_staff=True` and `is_superuser=False` (least privilege — denied `403` on `/api/backup/json/`).
- **Students (`SG23CSE001`–`SG23CSE180`)**: Authenticate via `/student-login/` (or `/student/login/`) for `/my-attendance/` and `/leave/`, and check in via rotating QR + classroom PIN in class.

> Always rotate production credentials using `python manage.py changepassword <username>` or environment variables (`DEMO_HOD_PASSWORD`, `DEMO_PROF1_PASSWORD`, `DEMO_PROF2_PASSWORD`).

### Seeded Academic Dataset
- **180 CSE Students (`SG23CSE001`–`SG23CSE180`)** — Section A (`001–060`), Section B (`061–120`), Section C (`121–180`).
- **7 Departments**: `CSE`, `AI&DS`, `ECE`, `EEE`, `ME`, `CIVIL`, `CSD`.
- **5 Courses**: `22CS51`, `22CS52`, `22CS53` (Sec A), `22CS51B` (Sec B), `22CS51C` (Sec C).
- **7 Sessions**: 6 historical completed sessions + 1 active live session (`22CS51`, Room `LH-204 (Block B)`, PIN `4826`, 18/60 checked in including 1 shared-device proxy alert demo on `SG23CSE018`).
- **Shortage Demo USNs (`<75%`)**: `SG23CSE013`, `SG23CSE027`, `SG23CSE049`, `SG23CSE075`, `SG23CSE140`.
- **Sample Leave/OD Requests**: 2 pending (`SG23CSE013` Hackathon OD, `SG23CSE027` Medical).
- **Sample Audit Logs**: 3 recorded faculty actions.

---

## 12. Performance Engineering & Measured Benchmarks

| Endpoint / Operation | Before Optimization | After Optimization | Gain |
| --- | --- | --- | --- |
| `/api/sessions/<id>/qr/` | `109.6 ms` | **`5.5 ms`** (120s cache) | **~20× faster** |
| `/api/sessions/<id>/state/` | `16,051 bytes` per poll | **`0 bytes`** (`304 Not Modified`) | **100% saved when unchanged** |
| `/history/` SQL queries | `1 + 2N` (N+1) | **Constant `5` queries** | Scales cleanly |
| `detect_local_ip()` | UDP socket every poll | **Cached 60s** | Zero per-poll overhead |
| `/api/health/` DB ping | *(none)* | **`1.93 ms`** | Live ops telemetry |

---

## 13. Automated Testing Suite (21 Tests)

Run with `python manage.py test -v 2`. All **21 tests pass (`OK`)**:

1. `test_unauthenticated_users_cannot_access_faculty_pages_or_apis`
2. `test_non_staff_user_gets_403_on_faculty_routes`
3. `test_authenticated_faculty_pages_render_ok`
4. `test_public_student_routes_render_ok`
5. `test_token_rotation_and_grace_window`
6. `test_expired_session_auto_closes_and_blocks_checkin`
7. `test_wrong_cohort_usn_is_rejected`
8. `test_pin_brute_force_lockout_triggers`
9. `test_duplicate_device_cookie_and_localstorage_detection`
10. `test_receipt_uses_unguessable_uuid`
11. `test_csv_export_neutralizes_formula_injection`
12. `test_csv_bulk_import_students`
13. `test_regenerate_pin_api`
14. `test_health_endpoint_and_etag_304`
15. `test_extend_session_and_shortage_csv`
16. `test_mark_late_status_and_short_uuid_receipt`
17. `test_backup_json_requires_superuser_and_section_filter`
18. `test_geofence_haversine_flag_and_block`
19. `test_recovery_plan_math_and_notice_letter`
20. `test_leave_od_approval_and_audit_log`
21. `test_pwa_scanner_and_command_palette`

---

## 14. Setup, Local Demo & Cloud Deployment Guide

### Local Setup
```bash
git clone https://github.com/ravichandraa0011/Real-Attend.git
cd Real-Attend
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_university
python manage.py runserver 0.0.0.0:8080
```
Or simply double-click **`start_real_attend.bat`** on Windows.

### Cloud Deployment (Render Blueprint)
Connect `https://github.com/ravichandraa0011/Real-Attend` to Render — `render.yaml` automatically installs `requirements.txt` + `requirements.prod.txt`, runs `migrate` + `collectstatic`, starts `gunicorn` over HTTPS, configures `/api/health/` health checks, enables WhiteNoise static serving, connects PostgreSQL via `DATABASE_URL`, and uses `PUBLIC_BASE_URL` for QR check-in links. Always set `DJANGO_DEBUG=False`, `DJANGO_SESSION_COOKIE_SECURE=True`, `DJANGO_CSRF_COOKIE_SECURE=True`, and a strong `DJANGO_SECRET_KEY`.

---

## 15. Environment Variables Reference

| Variable | Default | Purpose |
| --- | --- | --- |
| `PORT` | `8080` | Default server port for QR URLs & CSRF origins |
| `DJANGO_SECRET_KEY` | dev fallback | Strong secret key in production |
| `DJANGO_DEBUG` | `True` | Set `False` in production (enables HTTPS cookies & HSTS) |
| `DJANGO_ALLOWED_HOSTS` | local + LAN IP | Comma-separated extra allowed hosts |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | local + LAN URL | Comma-separated HTTPS/custom origins |

---

## 16. Semester Exam Viva Q&A Bank

- **Q: How does Real-Attend stop a student from sharing the QR code on WhatsApp?**  
  *A:* Tokens rotate every 15–60s (12s grace window), require a projector-only 4-digit PIN (locked 60s after 5 wrong tries), and optionally verify GPS Haversine distance from the classroom.
- **Q: How does it detect a shared device even if someone clears `localStorage`?**  
  *A:* It pairs `localStorage` + `User-Agent` (`device_hash`) with a cryptographically signed `HttpOnly` cookie (`su_dev_id` → `cookie_hash`) plus soft IP correlation (`> 2` USNs per IP).
- **Q: What prevents Excel formula attacks when faculty export attendance?**  
  *A:* `csv_safe()` neutralizes cells beginning with `=`, `+`, `-`, `@`, `\t`, or `\r` by prefixing `'`.
- **Q: How do you prevent students from seeing each other's receipts?**  
  *A:* Receipts use unguessable UUIDv4 URLs (`/receipt/<uuid>/`); sequential integer IDs return `404`.
- **Q: How did you optimize real-time polling for large classes?**  
  *A:* Added DB indexes, cached QR PNGs (`20×` faster) and LAN IP lookups, eliminated N+1 queries on `/history/`, added HTTP `ETag`/`304` (0-byte unchanged polls), and paused polling on hidden tabs.

---

## 17. Honest Limitations & Future Roadmap
- Pure browser apps cannot read hardware IMEI/MAC addresses — a determined attacker using two separate physical phones on separate cellular IPs without GPS can still bypass browser fingerprinting.
- **Future Phase Roadmap:**
  1. **WebAuthn Passkeys / Biometrics** (hardware-bound FaceID/Fingerprint per student).
  2. **University SSO / Google Workspace OAuth** (zero-friction verified student identity).
  3. **Automated Email / SMS Shortage Alerts** (weekly digest to students/parents below 75%).
  4. **Redis + Django Channels WebSockets** for multi-worker horizontal scaling across an entire campus.
  5. **PostgreSQL + Docker Compose** turnkey deployment stack.

---

## 18. Git Release History

| Commit | Summary |
| --- | --- |
| `62fdf4e` | Major upgrade: GPS classroom geofencing, PWA + `/scan/` QR scanner, `Ctrl+K` palette, Leave/OD workflow, 75% recovery math, shortage notices & `AuditLog` |
| `a7d3c6d` | Audit & enhance: WhiteNoise fix, Edit Student / Delete Course UI, Section filter, Late status, Download QR, JSON backup, short UUID refs, unmarked-first check-in & favicon |
| `3ba3df2` | Accelerate platform: DB indexes, QR & LAN IP caching, `ETag` `304`, N+1 fix, health API, shortage CSV, `+15m` extend, shortcuts & deploy pack |
| `35f977e` | Seed `SG23CSE001`–`SG23CSE180` (180 students across Sec A/B/C), demo accounts & refreshed screenshots |
| `b9be6ed` | Real Chrome-captured screenshots, Mermaid system design diagrams, port fix & Real-Attend README |
| `c1c1854` | Security hardening: RBAC auth, PIN lockout, cookie+device anti-proxy, UUID receipts, CSV safety & bulk import, student self-check |
| `10bc0be` | Initial commit: Sharnbasva University Smart QR Attendance Platform |
