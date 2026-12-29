# Real-Attend — Complete UI/UX Guide (हिंदी + Technical English)

**संस्था (Institution):** Sharnbasva University, Kalaburagi, Karnataka  
**प्रोजेक्ट (Project):** Real-Attend — Smart QR Attendance Platform  
**Tech Stack (Frontend):** Django Templates + Vanilla CSS (`su_platform.css`) + Vanilla JavaScript (`14` modules) — **Zero frameworks, Zero build steps, 100% free & open-source**  
**Total Screens:** **23 Screens** (`14` Faculty/Admin + `9` Student/Public)  
**Fonts:** Self-hosted Variable `.woff2` (`Plus Jakarta Sans` + `JetBrains Mono` = `58.8 KB` total)

---

## 1. Design Vision & Creative Philosophy ("The Room Fills Up")

Real-Attend का पूरा UI/UX **3 Core Principles** पर बना है:

1. **Institutional Precision (संस्थागत सटीकता):** Sharnbasva University की आधिकारिक पहचान (Navy Blue + Heritage Gold) को साफ, आधुनिक, professional रूप में पेश किया गया है — **Linear** की restrained hierarchy, **Stripe** की dashboard clarity, **Apple** की crisp typography, और **Material Design 3** के smooth tactile interactions से प्रेरित।
2. **Calm Utility (शांत उपयोगिता):** Attendance लेना तनावपूर्ण या policing जैसा नहीं लगना चाहिए। Creative direction है **"The Room Fills Up"** — जैसे-जैसे students check-in करते हैं, classroom का grid धीरे-धीरे भरता है।
3. **Intelligent Interaction (समझदार इंटरैक्शन):** हर pixel का उद्देश्य है, हर button click का immediate feedback है, और हर error साफ बताता है कि **क्या हुआ** और **अब क्या करना है**।

---

## 2. Brand Identity, Color Palette & Design Tokens

पूरे प्रोजेक्ट में Light और Dark — दोनों themes में centralized CSS variables ([su_platform.css](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/static/FacultyView/su_platform.css)) इस्तेमाल होते हैं:

### Light vs Dark Theme Tokens

| CSS Token | Light Theme | Dark Theme | उपयोग (Where Used) |
| :--- | :--- | :--- | :--- |
| `--su-canvas` | `#F5F7FB` | `#060D1A` | मुख्य page background |
| `--su-surface` | `#FFFFFF` | `#0D1E36` | Cards, panels, modals, popovers |
| `--su-surface-elevated` | `#FFFFFF` | `#122645` | Elevated dark surfaces & menus |
| `--su-surface-subtle` | `#F1F5F9` | `#132844` | Pill tracks, inputs, table headers |
| `--su-navy` | `#0B2545` | `#134074` | Primary headers, primary CTA buttons |
| `--su-royal` | `#134074` | `#1D5699` | Interactive royal blue accents & hover states |
| `--su-gold` | `#C8962E` | `#DFA839` | **सिर्फ fills, borders, strokes और graphic badges के लिए** |
| `--su-gold-text` | `#8A6212` (`5.47:1` AA) | `#E8B84B` (`7.80:1+` AA) | Text-safe gold links & labels (WCAG AA compliant) |
| `--su-gold-ink` | `#071A33` (`7.80:1+`) | `#071A33` (`9.0:1+`) | Gold buttons के ऊपर लिखा dark text |
| `--su-success` | `#0D7A5F` | `#34D399` | Present / Eligible / Approved / Live |
| `--su-warning` | `#B45309` | `#FBBF24` | Late / Pending / Watch / At-Risk |
| `--su-danger` | `#B42318` | `#FCA5A5` | Flagged / Shortage / Critical / Rejected |
| `--su-info` | `#1D4ED8` | `#60A5FA` | Excused / OD / Info badges |

> **WCAG Contrast Rule:** Brand Gold (`#C8962E`) white background पर text के लिए बहुत light होता है, इसलिए text के लिए अलग darker accessible token `--su-gold-text` (`#8A6212`, `5.47:1` contrast) बनाया गया है।

---

## 3. Typography & Self-Hosted Font Performance

दोनों fonts को Google Fonts CDN पर निर्भर रहने की जगह **स्थानीय रूप से self-host** किया गया है ([fonts.css](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/static/FacultyView/fonts.css)):

| Font Family | File & Size | कहाँ इस्तेमाल होता है |
| :--- | :--- | :--- |
| **`Plus Jakarta Sans`** | `PlusJakartaSans-latin.woff2` (`27.3 KB`) | UI labels, headings, body text, buttons (`font-weight: 400–800`) |
| **`JetBrains Mono`** | `JetBrainsMono-latin.woff2` (`31.4 KB`) | USNs (`SG23CSE001`), PIN tiles, timestamps, percentages, counts (`tabular-nums`) |

- **`font-display: swap`** + `<link rel="preload" as="font">` से Zero Flash / Zero Layout Shift (CLS) मिलता है।
- **`tabular-nums`** की वजह से live polling में `59 → 60` या `84.9% → 85.0%` बदलते वक्त numbers हिलते नहीं हैं।
- **Pre-paint Theme Loader:** [theme-init.js](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/static/FacultyView/js/theme-init.js) `<head>` में synchronously load होता है, इसलिए Dark mode refresh करने पर कोई white flash नहीं दिखता।

---

## 4. Global Navigation Shell & Shared UX Patterns

सभी authenticated Faculty screens एक ही predictable, airy, sticky shell ([base.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/templates/base.html)) इस्तेमाल करते हैं:

### Upper Pill Navigation Bar (`66px` sticky)
- **Left:** Sharnbasva University shield crest (subtle gold sheen sweep के साथ) + **Real-Attend** lockup।
- **Center (Floating Pill Dock):** 5 मुख्य links — `Live` · `History` · `Analytics` · `Alerts` · `Roster` + **`More ▾`** popover (`Leave / OD`, `Faculty Approvals` [superuser], `Audit Log`, `System Health`, `Student Portal`)।
  - Cross-page **sliding active pill thumb** (`sessionStorage` में पिछली position याद रखकर smoothly glide करता है)।
- **Right Utilities:** Live Session status pill (GPU pulse ring के साथ), **`⌘K` / `Ctrl+K` Command Palette** button, Light/Dark Theme toggle, और Account avatar dropdown (`Sign out` POST form)।
- **Mobile (`≤1020px`):** Hamburger button smooth slide-down drawer खोलता है (`aria-expanded` synced, `max-height` + `opacity` transition)।

### Keyboard Shortcuts & Power-User Controls
| Shortcut | Action |
| :--- | :--- |
| `Ctrl+K` / `⌘K` | Global Command Palette (search students, courses, actions; `↑↓` navigate, `↵` open, `Esc` close) |
| `/` | Live Roster search box पर focus |
| `R` | QR code तुरंत rotate करें |
| `P` | Projector Mode खोलें |
| `N` | New Session modal खोलें |
| `F` / `S` / `Esc` | Projector Mode में Fullscreen / Sound Chime / Exit |

### Unified Status Badge Component
पूरे प्रोजेक्ट में ad-hoc रंगीन pills की जगह **एक ही reusable component** ([status_badge.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/templates/includes/status_badge.html)) चलता है।  
हर badge **3 non-color cues** देता है (colorblind-safe!):
1. Semantic Color (`Emerald` / `Amber` / `Crimson` / `Blue` / `Neutral`)
2. Inline SVG Icon (`✓` Present, `◔` Late/Pending, `▲` Flagged/Shortage, `📅` OD/Excused, `○` Absent)
3. Clear Text Label (`Present`, `Pending`, `Needs Review`, `Below 75%`, आदि)

---

## 5. End-to-End User Journeys (Step-by-Step UX Flows)

### A. Faculty Live Classroom Journey
```mermaid
flowchart LR
    A["/login/ Sign In"] --> B["/ Live Console"]
    B --> C["+ New Session Modal (Pills & Toggle Cards)"]
    C --> D["QR Ring + Keycap PIN + Live Room Grid"]
    D --> E["/projector/<id>/ Fullscreen Mode"]
    E --> F["Live Roster Polling (ETag 304)"]
    F --> G["Confirm Pending Flag / Photo Compare / Undo Toast"]
    G --> H["End Session -> CSV / A4 Print Report"]
```

### B. Student Check-In & Self-Service Journey
```mermaid
flowchart LR
    A["/student/ Portal Hub"] --> B["/scan/ Camera Scanner"]
    B --> C["/checkin/<token>/ Mobile Check-In"]
    C --> D["Select USN + PIN + GPS/Selfie (if enabled)"]
    D --> E["/receipt/<uuid>/ Privacy-Minimized Receipt"]
    E --> F["/my-attendance/ Recovery Path"]
    F --> G["/leave/ Leave or OD with Proof Upload"]
```

---

## 6. Signature UI/UX Features (Project की खास पहचान)

### 6.1 Live Room Grid (*"The Room Fills Up"*)
- **कहाँ दिखता है:** Projector Mode (बड़ा horizontal grid) और Faculty Dashboard (compact sidebar widget)।
- **कैसे काम करता है:** `total_eligible` के बराबर rounded square cells render होते हैं; हर check-in पर अगला cell emerald रंग में smoothly fill होता है (`scale(0.82) → scale(1)`).
- **100% Privacy Guarantee:** कोई नाम नहीं, कोई USN नहीं, कोई seat-to-student mapping नहीं — सिर्फ anonymous live headcount (`18 of 60 seats`) और `aria-label`।

### 6.2 Recovery Path (75% Attendance Action Plan)
- **कहाँ दिखता है:** `/my-attendance/` (overall + हर subject के नीचे)।
- **कैसे दिखता है:** `0%–100%` horizontal progress track पर `75%` vertical gold marker।
- **Below `75%`:** Discrete numbered **step chips** (`+1`, `+2`, `+3`… up to `12`, फिर `+N more`) दिखाते हैं कि `75%` तक पहुँचने के लिए लगातार कितनी classes attend करनी होंगी।
- **At/Above `75%`:** Emerald bar + **Safe Buffer badge** (*"Safe (X)"* — बिना shortage हुए कितनी classes miss कर सकते हैं)।

### 6.3 4-Step Faculty First-Run Checklist
जब कोई नया faculty member पहली बार login करता है (कोई session न हो), blank screen की जगह guided checklist आती है:
1. **Create Course** → `/roster/`
2. **Import Roster** → `/roster/`
3. **Start Session** → New Session Modal
4. **Open Projector** → `/projector/<id>/`

### 6.4 Static Crisp White QR Plate (Zero Distraction, Instant Scanning)
- Dashboard और Projector — दोनों पर **100% stationary white quiet-zone QR plate** रखी गई है (continuous conic-gradient rotation हटा दी गई है ताकि back-row camera focus कभी distract न हो)।
- **Zero-Crossfade QR Swap:** अगला QR पहले memory में `new Image()` से preload होता है और `onload` fire होने पर ही swap होता है — पुराना QR कभी fade, blur या double नहीं होता!

### 6.5 Free Browser-Native Selfie / Live Photo Capture
- **Script:** [selfie-capture.js](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/static/FacultyView/js/selfie-capture.js) (`getUserMedia` + `<canvas>`, **zero paid APIs**)।
- **Controls:** `Open Camera` → `Capture Photo` / `Flip` / `Retake` + `Upload Photo` fallback (webcam न होने पर भी काम करता है)।
- **UI Safety:** `[hidden] { display: none !important; }` ensure करता है कि शुरुआत में सिर्फ `Open Camera` और `Upload Photo` दिखें।
- **Faculty Compare Modal:** Live Roster पर `Photo` button click करने से **Registered Reference Photo vs Live Check-In Photo** side-by-side दिखती है (honestly labeled as visual verification, not fake biometric AI)।

---

## 7. Complete Screen-by-Screen UI/UX Inventory (All 23 Screens)

### Faculty & Admin Screens (14 Templates)

| # | Screen & Route | File | मुख्य UI/UX Details |
| :--- | :--- | :--- | :--- |
| 1 | **Faculty Login** (`/login/`) | [login.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/login.html) | Split layout: left architectural navy stage + feature cards + stack chips; right clean auth card with show/hide password toggle (`44×44px`), Caps Lock warning, quick links to Student Portal / QR Scanner / Faculty Register. Demo card defaults **OFF** (`DEMO_MODE=False`) with zero hardcoded passwords. |
| 2 | **Live Attendance Dashboard** (`/`) | [dashboard.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/dashboard.html) | Above-the-fold layout (`1366×768`): header + session switcher (custom dropdown with live green pill) + `Clone`, `+ New Session` (gold), `Projector Mode`, `Export CSV`, `Print Report`. 4 KPI cards with tweening numbers. Left: rotating gold QR ring + timer arc + keycap PIN tiles + compact Room Grid + Copy URL. Right: live roster + `Actions ▾` overflow menu (`Mark All Present`, `Clear Flags`, `Simulate Clean/Proxy`, `Reset`) with **confirm modal + 10-second Undo toast**. |
| 3 | **Projector Mode** (`/projector/<id>/`) | [projector.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/projector.html) | Back-row legible high-contrast dark navy stage. Left: oversized QR inside rotating gold border ring + GPU `scaleX` countdown bar. Right: Course title, oversized **keycap PIN tiles**, radial percentage gauge, `present/total`, anonymous *"The Room Fills Up"* grid. Controls: Sound Chime, Fullscreen, `Esc` Exit. |
| 4 | **Attendance History** (`/history/`) | [history.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/history.html) | Course filter dropdown, 4 summary KPIs, interactive gold **SVG Trend / Bar chart toggle** (`75%` dashed target line + hover/focus tooltip), clean sessions table with progress bars (`data-width` hydrated), alert pluralization (`1 alert` vs `N alerts`), Open / CSV / Print / Soft-Delete archive actions. |
| 5 | **Retention Analytics** (`/analytics/`) | [analytics.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/analytics.html) | 4 risk-tier KPIs (`Healthy`, `Watch`, `At-Risk`, `Critical`), cohort distribution flex bar (`data-flex`), **Day × Time-Slot Absenteeism Heatmap**, course benchmark table, proxy anomaly feed, advising/intervention note form. |
| 6 | **Alerts Queue** (`/alerts/`) | [alerts.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/alerts.html) | Restrained at-risk student outreach list with consecutive absence streak count, SMS draft copy, and confirmation-gated email dispatch logged in `AuditLog`. |
| 7 | **Student Roster & Courses** (`/roster/`) | [roster.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/roster.html) | Branch/Year/Section filters, CSV bulk import modal + sample CSV, Shortage `<75%` CSV export, Add/Edit/Remove student modals, course management with ownership guard, unified status badges (`Below 75%` / `Eligible`). |
| 8 | **Leave / OD Management** (`/leaves/`) | [leaves.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/leaves.html) | Status filter tabs (`All`/`Pending`/`Approved`/`Rejected`), protected `View Proof` button (serves document via `/media-private/leave/<id>/` with `nosniff`), Approve/Reject forms (session-linked approval automatically marks `excused`). |
| 9 | **Faculty Approvals Queue** (`/approvals/`) | [approvals.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/approvals.html) | Superuser-only queue showing applicant photo thumbnail, department, employee ID, multi-course assignment dropdown, and Approve/Reject actions. |
| 10 | **Faculty Registration** (`/faculty/register/`) | [faculty_register.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/faculty_register.html) | Self-service lecturer application form with department selector, optional live camera photo capture, and clear confirmation screen noting HoD approval requirement. |
| 11 | **Audit Log** (`/audit/`) | [audit.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/audit.html) | Filterable immutable activity table showing timestamp, actor, action, target, before/after counts, optional manual-edit reason, and IP address. |
| 12 | **System Health** (`/system/`) | [system_status.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/system_status.html) | Live telemetry KPIs (Security Posture score, DB latency ms, Cohort count, Audit count), 10-point Live Security Control Matrix, Linux stack cards (`Nginx`, `PostgreSQL`, `Redis`), superuser redacted JSON backup link. |
| 13 | **Official Attendance Register (A4)** (`/sessions/<id>/report/`) | [report.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/report.html) | True **A4 `@page` print layout** (`14mm` margins, repeating `<thead>`, `break-inside: avoid` rows & signature block), strips nav/footer automatically when printing. |
| 14 | **Shortage Notice (A4)** (`/students/<USN>/notice/`) | [shortage_notice.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/templates/FacultyView/shortage_notice.html) | Printable formal university letter with Ref code, subject-wise table, exact consecutive classes needed to reach `75%`, semantic heading classes (`.notice-heading-shortage` / `.notice-heading-ok`). |

### Student & Public Screens (9 Templates)

| # | Screen & Route | File | मुख्य UI/UX Details |
| :--- | :--- | :--- | :--- |
| 15 | **Student Portal Hub** (`/student/`) | [portal.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/portal.html) | Dark navy hero card with 3-step visual guide (`1 Point & Scan`, `2 Select USN & PIN`, `3 Instant Receipt`), live active class banner (when logged in), 4 interactive `.tilt-card` tiles (`Scanner`, `My Attendance`, `Register`, `Leave/OD`), zero mobile overflow at `390px`. |
| 16 | **Student Login** (`/student-login/` & `/student/login/`) | [student_login.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/student_login.html) | Clean focused card with Dark/Light parity, case-insensitive USN input, show/hide password toggle, Caps Lock hint, links to Register / Student Hub / Scanner / Faculty Login. |
| 17 | **Student Registration** (`/student/register/`) | [register.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/register.html) | USN claim or new profile form with Department/Year/Section pickers + free live browser camera photo capture (`Open Camera` / `Upload Photo`). |
| 18 | **Mobile QR Check-In** (`/checkin/<token>/`) | [checkin.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/checkin.html) | One-handed thumb-friendly mobile layout (`padding-bottom: 104px` + **sticky bottom confirm bar**). Live USN search, unmarked students listed first, preserves selection & PIN on error, dynamic 4- or 6-digit PIN placeholder, transparent GPS states (`Requesting location...`, `Good signal` / `Weak signal`, step-by-step `Permission denied` help + Retry button), optional required live photo capture, live lockout countdown timer. |
| 19 | **Camera QR Scanner** (`/scan/`) | [scanner.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/scanner.html) | Dark viewfinder with gold dashed reticle & sweeping beam (`prefers-reduced-motion` safe), native `BarcodeDetector` polling (stops camera stream cleanly when unsupported), manual text box accepting full URL, `/checkin/...`, or raw token with same-origin guard. |
| 20 | **Verification Receipt** (`/receipt/<uuid>/`) | [receipt.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/receipt.html) | Animated check-circle pop (Emerald for confirmed, **Amber clock `"Pending Verification"`** when `record.status == "pending"`). Privacy-minimized fields only: `Course`, `Status`, `Recorded`, and `Receipt Ref` (`SU-XXXXXXXX`). Omits name, USN, and room. |
| 21 | **My Attendance & Recovery** (`/my-attendance/`) | [my_attendance.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/my_attendance.html) | Authenticated student dashboard (USN search bar shown **only** to staff). Profile photo thumbnail, live class banner, radial overall gauge, **Recovery Path** track + step chips (per-course & overall), Leave/OD status tracker, recent receipts list, `Sign Out` button. |
| 22 | **Leave / OD Submission** (`/leave/`) | [leave_submit.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/leave_submit.html) | Category-specific descriptions (`medical`, `od_event`, `od_sports`, `personal`), allowed file types & `5 MB` max shown upfront, live XHR **upload progress bar**, preserves form values on validation error, clean confirmation screen with `LV-XXXXXXXX` reference ID. |
| 23 | **Status / Expired / Error States** | [status.html](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/StudentView/templates/StudentView/status.html) | Friendly branded recovery screen for `QR Expired`, `Session Closed`, `403`, `404`, `500`, and `Attendance Recorded` with clear next-step guidance. |

---

## 8. Custom Controls, Modals & Interactive Micro-Patterns

| Component | File | क्यों बेहतर है |
| :--- | :--- | :--- |
| **Portaled Full-Viewport Modals** | `app-shell.js` (`SU.portalModals()`) | हर `.modal-backdrop` को `document.body` में portal करता है + background scroll lock (`modal-open`), ताकि modal कभी card या scroll container के अंदर न कटे। |
| **Custom Linear/Stripe Dropdowns** | `app-shell.js` (`SU.enhanceSelects()`) | Native ugly OS `<select>` menus को keyboard-accessible (`↑↓`, `Enter`, `Esc`), live-pill वाले custom dropdowns से replace करता है (Progressive Enhancement — native `<select>` sync रहता है)। |
| **One-Click Segmented Pills** | `dashboard.html` + `app-shell.js` | New Session modal में `QR Rotation` (`15s`/`20s`/`30s`/`60s`) और `Auto-Close Window` (`10m`/`20m`/`50m`/`90m`/`Manual`) बिना scroll किए 1 tap में चुने जाते हैं (Stitch-designed)। |
| **Toggle Switch Cards** | `dashboard.html` + `su_platform.css` | PIN, One-Device Lock, Live Photo, और GPS options साफ clickable switch cards में title + short description के साथ। |
| **Stacked Toast System + 10s Undo** | `app-shell.js` (`SU.toast()`) | Sonner-style stacked toasts with drag-to-dismiss, progress bar timer, pause-free cleanup, और bulk actions के लिए **10-second Undo button**। |
| **New Session Reopen Modal** | `dashboard.html` + `dashboard.js` | Closed session reopen करते वक्त mandatory audit reason मांगता है (server-side validation के साथ match)। |

---

## 9. Motion System & GPU-Composited Animations

सभी animations **सिर्फ GPU-composited properties (`transform`, `opacity`)** इस्तेमाल करती हैं ताकि 60fps smoothness मिले और layout thrash न हो:

- **Top Progress Bar (`.nav-progress`):** Gold NProgress-style `scaleX` bar page navigation और API calls के दौरान।
- **Sliding Nav Pill (`.unav-pill-thumb`):** Cross-page `M3 default spatial` (`cubic-bezier(0.38, 1.21, 0.22, 1.00)`) glide।
- **Sliding Filter Pill Thumb (`.seg-thumb`):** Roster `All`/`Present`/`Absent`/`Flagged` और History `Trend`/`Bars` के बीच smooth slide।
- **Rotating QR Gold Ring (`.qr-ring-shell::before`):** `6.5s linear infinite` border ring (QR plate 100% स्थिर)।
- **Gold Crest & CTA Sheen (`.crest-shine::after`, `.btn-gold::after`):** Subtle diagonal light sweep।
- **Live Pulse Ring (`.live-dot::after`):** `gpuPulseRing` outward fade।
- **Tactile M3 Ripple (`.su-ripple`):** Button press पर pointer origin से subtle ripple + `scale(0.96)` spring press।
- **Number Tweening (`SU.tweenNumber()`):** KPI numbers (`Present`, `Absent`, `%`, `Flagged`) smoothly count up/down।
- **3D Tilt Cards (`.tilt-card`):** Pointer hover पर subtle perspective tilt (fine-pointer devices only)।
- **Receipt Checkmark Draw:** `stroke-dashoffset` draw animation on confirmed receipt।
- **Strict Reduced Motion:** `@media (prefers-reduced-motion: reduce)` हर non-essential animation, rotation, sweep और tilt को तुरंत disable करता है।

---

## 10. Microcopy & Jargon-Free Student Experience

सभी user-facing messages एक ही file **[FacultyView/ui_strings.py](file:///c:/Users/ravic/11/QR-Attendance-System-main/QR-Attendance-System-main/FacultyView/ui_strings.py)** में centralized हैं:

- **Student-Facing Ban List:** स्टूडेंट UI में कोई scary security jargon नहीं — ❌ *"anti-proxy"*, *"device hash"*, *"token"*, *"grace window"*, *"HMAC"*।
- **Formula for Every Error:** **`What happened` + `What to do next`**  
  - उदा.: *"This QR code has refreshed. Ask your faculty to show the newest QR and scan it again."*  
  - उदा.: *"That classroom PIN didn't match. Check the screen and try again (3 attempts left)."*
- **Faculty Copy:** संक्षिप्त, operational, audit-friendly।

---

## 11. Accessibility (WCAG AA), Security/CSP & Responsive Breakpoints

### Strict CSP & Clean Code Architecture
- **`Content-Security-Policy` Middleware:** `QR_Attendance_System/middleware.py` हर response पर strict `script-src 'self'`, `object-src 'none'`, `frame-ancestors 'none'`, `form-action 'self'` headers attach करता है (और protected media views की narrower `default-src 'none'; sandbox` policy preserve करता है)।
- **Zero inline `<script>` bodies** और **zero inline `onclick=` / `onchange=` / `onsubmit=`** पूरे HTML templates में।
- **Zero `|safe` JSON blocks** — सभी JSON payloads Django's `json_script` (`historyTrendJson`, `initialStateJson`, `projectorStateJson`) से safely serialize होते हैं।
- **Zero dynamic `style="width: {{ ... }}"`** — सभी progress bars & heatmap segments `data-width` / `data-left` / `data-flex` से JS द्वारा hydrate होते हैं (VS Code में **zero red squigglies**)।

### Responsive Breakpoints
| Breakpoint | Layout Behavior |
| :--- | :--- |
| **`≥ 1041px` (Desktop)** | Full upper pill dock, 4-column KPI grid, sticky QR card + live roster side-by-side (`max-width: 1420px`) |
| **`681px–1040px` (Tablet)** | 2-column KPI grid, stacked workspace, mobile slide-down nav drawer (`≤1020px`) |
| **`≤ 680px` (Mobile)** | Single-column forms/cards, `min-height: 44px` tap targets, horizontal-scroll tables, sticky thumb CTA on check-in |
| **Print (`@page A4`)** | `14mm` margins, nav/footer/toasts hidden, crisp dark ink on white paper, repeating table headers |

---

## 12. JavaScript Module Architecture (14 Focused Vanilla Modules)

| File | Responsibility |
| :--- | :--- |
| `theme-init.js` | Pre-paint `data-theme` initializer in `<head>` (zero dark-mode flash) |
| `app-shell.js` | `SU` namespace: toasts/undo, `tweenNumber`, ripples, NProgress, sliding nav/segment thumbs, `portalModals`, `enhanceSelects`, `Ctrl+K` Command Palette, `data-width`/`data-left`/`data-flex` hydration, `.tilt-card` |
| `dashboard.js` | Live polling (`ETag 304`), Room Grid, QR preload-on-`onload` swap, PIN keycaps, Roster filtering, bulk modals + 10s Undo, Reopen reason modal, Demo Simulator, Photo Compare modal |
| `projector.js` | Projector polling, zero-crossfade QR swap, `scaleX` countdown bar, keycap PIN, radial gauge, anonymous Room Grid, WebAudio chime, Fullscreen & keyboard shortcuts |
| `history.js` | Interactive SVG Trend / Bar chart toggle, hover/focus tooltip, soft-delete confirmation with CSRF fallback |
| `checkin.js` | Live USN search, sticky selected hint, GPS states + retry guidance, lockout countdown |
| `selfie-capture.js` | Free browser camera capture (`getUserMedia` + `<canvas>`), flip/retake, file upload fallback |
| `scanner.js` | Native `BarcodeDetector` polling, same-origin `/checkin/` validation, clean camera track cleanup |
| `my-attendance.js` | Overall radial ring animation + Recovery Path `data-width`/`data-left` hydration |
| `leave-submit.js` | Category descriptions, 5 MB file check, XHR upload progress bar, re-bind on validation error |
| `auth-login.js` | Show/hide password toggle (`44×44px`) + Caps Lock detection |
| `roster.js` / `analytics.js` / `alerts.js` | Page-specific modals, filters, charts, and outreach confirmation dialogs |

---

## 13. Verified UI/UX Quality Summary

- **Automated Django Tests:** `53/53` passing (includes CSP header check, pending-flag reject reason, projector `< 2s` & no-ring check, `DEMO_MODE=False` simulator block, `create_demo_accounts` flag preservation, `rotate_student_passwords --confirm`, student scope isolation, faculty approval gate, photo sanitization).
- **Playwright Visual & Runtime QA** (desktop `1440×900`, mobile `390×844`, Light & Dark themes, Projector Mode):
  - `TOTAL_ERRORS = 0` (zero JS/console/CSP errors)
  - `TOTAL_OVERFLOWS = 0`
  - `DASHBOARD_QR_RING_SHELL = True`
  - **Earlier full Phase 6 `axe-core` audit:** `0` serious/critical accessibility violations, `9/9` Projector QR frames with zero crossfade, keyboard-only E2E check-in & Leave/OD flows passing, A4 PDFs verified.

---

## 14. Viva / Exam Quick Q&A (UI/UX Highlights)

- **Q: Why didn't you use React / Tailwind?**  
  *A:* Django templates + vanilla CSS/JS keep the project zero-build, ultra-fast, CSP-safe (`script-src 'self'`), easy to run on any college Linux/Windows machine with only Python packages, and still deliver Material 3-level smoothness.
- **Q: How do you prevent students from getting confused when QR rotates mid-scan?**  
  *A:* Two layers: visually, the QR plate stays 100% stationary while only the gold border ring animates, and the next QR preloads in memory (`onload`) with zero crossfade; functionally, a 12-second server grace window lets in-flight scans finish smoothly.
- **Q: Why is the Live Room Grid anonymous?**  
  *A:* Because *"The Room Fills Up"* should motivate attendance communally without shaming latecomers or leaking student seats/names on a public classroom projector.
- **Q: How is the UI accessible for colorblind and keyboard users?**  
  *A:* Every status badge combines color + icon + text label, gold text uses a separate `5.47:1` AA token (`#8A6212`), touch targets enforce `≥ 44px`, and every flow (`Ctrl+K`, check-in, Leave/OD, modals, dropdowns) works fully by keyboard.
- **Q: Is the camera selfie feature paid?**  
  *A:* No — it uses free browser-native `getUserMedia` + `<canvas>` + Pillow JPEG sanitization for visual verification by faculty. Automated biometric face recognition is documented as future work.
