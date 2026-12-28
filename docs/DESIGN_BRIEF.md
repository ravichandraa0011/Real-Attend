# Real-Attend — Design Brief (`v2.0`)

**Institution:** Sharnbasva University, Kalaburagi  
**Creative Direction:** *"The Room Fills Up"* — Attendance should feel visible, communal, and supportive rather than policed or punitive.  
**Aesthetic:** Institutional Precision · Calm Utility · Intelligent Interaction (inspired by Linear, Stripe, Apple Typography, and Material Design 3).

---

## 1. Global Shell & Screen Hierarchy

### Application Shell
- **Sticky Upper Navigation Bar (`66px`, solid/frosted surface with hairline bottom border):**
  - Left: Sharnbasva University shield crest + **Real-Attend** lockup.
  - Center: Floating pill navigation dock (`Live`, `History`, `Analytics`, `Alerts`, `Roster`, plus `More ▾` popover for `Leave / OD`, `Audit Log`, `System Health`).
  - Right: Live Session status pill (with dot icon + text), `⌘K` Command Palette button, Light/Dark theme switcher, and Account avatar dropdown.
  - Mobile (`≤1020px`): Single-row header with hamburger button opening a smooth slide-down drawer (`aria-expanded` synced).
- **Content Container:** Centered `max-width: 1420px`, generous horizontal/vertical breathing room, responsive 1/2/3/4-column grids.
- **Standalone Flows** (Student Login, Faculty Login, QR Check-In, Scanner, Receipt, My Attendance, Leave Submit, Status/Expired): Clean focused card layouts with `<header>`, `<main>`, and `<footer>` landmarks, sharing the exact same Light/Dark CSS tokens and `localStorage.su_theme` preference.

### Screen Hierarchy (19 Screens)
- **Faculty & Admin (12):** Faculty Login · Live Attendance Dashboard · Projector Mode · Attendance History · Retention Analytics · Alerts Queue · Student Roster & Courses · Leave / OD Management · Audit Log · System Health · Official Attendance Register (A4) · Shortage Notices (A4).
- **Student & Public (7):** Student Login · Mobile QR Check-In · QR Scanner · Attendance Verification Receipt · My Attendance (Recovery Path) · Leave / OD Submission · QR Expired / Error States.

---

## 2. Token Architecture

| Token | Light Theme | Dark Theme | Usage Rule |
| --- | --- | --- | --- |
| `--su-canvas` | `#F5F7FB` | `#060D1A` | Page background |
| `--su-surface` | `#FFFFFF` | `#0D1E36` | Cards, modals, popovers |
| `--su-surface-subtle` | `#F1F5F9` | `#132844` | Pill tracks, inputs, table headers |
| `--su-navy` | `#0B2545` | `#134074` | Primary headers, primary buttons |
| `--su-royal` | `#134074` | `#1B4F8F` | Interactive royal accent |
| `--su-gold` | `#C8962E` | `#DFA839` | **Fills, borders, strokes, graphic badges only** |
| `--su-gold-text` | `#8A6212` (`5.47:1` AA) | `#DFA839` (`7.80:1` AA) | Text-safe gold links & labels |
| `--su-gold-ink` | `#071A33` (`7.80:1+`) | `#071A33` (`9.0:1+`) | Ink placed **on top of** gold buttons/fills |
| `--su-success` | `#0D7A5F` | `#34D399` | Present / Eligible / Healthy |
| `--su-warning` | `#B45309` | `#FBBF24` | Late / Pending / Watch / At-Risk |
| `--su-danger` | `#B42318` | `#FCA5A5` | Flagged / Shortage / Critical |

**Typography:** `Plus Jakarta Sans` (UI & Headings) · `JetBrains Mono` with `tabular-nums` (USNs, PINs, timestamps, counts, percentages).

---

## 3. Signature Feature Specifications

### 3.1 Live Room Grid (*"The Room Fills Up"*)
- **Purpose:** Gives faculty and students an immediate, joyful, communal sense of the classroom filling up during check-in without exposing individual identities.
- **Privacy Guarantee (Strict):**
  - **Zero** student names, **zero** USNs, **zero** seat-to-student mapping stored in the DOM, JS state, or data attributes.
  - Renders **exactly `total_eligible` anonymous rounded square cells** (`div.room-cell`), filling the first `present_count` cells in check-in order (`data-filled="true"`).
  - Screen-reader label summarizes headcount only: `aria-label="Room occupancy: 18 of 60 students checked in"`.
- **Surfaces:**
  - **Projector Mode:** Prominent horizontal matrix directly beneath the Live Headcount (`18/60`), sized to stay crisp from the back row.
  - **Dashboard Compact Widget:** Slim miniature matrix inside the Live Console QR/stats column.
- **All 5 States:**
  1. `empty`: All `total_eligible` cells rendered softly unfilled (`--su-surface-subtle` border) with calm caption *"Waiting for the first check-in"*.
  2. `loading`: Subtle neutral pulse placeholders until initial session state resolves (no shimmer on Projector QR area).
  3. `error`: Grid keeps last known occupancy count, displays restrained muted warning *"Occupancy paused — retrying"*.
  4. `success`: Filled cells transition smoothly using `transform` & `opacity` into Emerald (`--su-success`) with a subtle scale-in (`scale(0.88) -> scale(1)`).
  5. `offline`: Cached last count stays visible with subtle offline indicator dot + text *"Offline — showing last count"*.
- **Mobile Layout (`375px`):** Auto-fit CSS grid (`repeat(auto-fill, minmax(12px, 1fr))` compact, `minmax(16px, 1fr)` projector) capped cleanly with zero horizontal overflow.
- **Dark-Mode Mapping:** Unfilled cells `rgba(255,255,255,0.08)` with `1px solid rgba(255,255,255,0.12)`; filled cells `#34D399` (`--su-success`).
- **`prefers-reduced-motion`:** Cells flip instantaneously with zero scale/opacity animation.

### 3.2 Recovery Path (Student My Attendance / Lookup)
- **Purpose:** Turns the `75%` attendance threshold from an intimidating red warning into a clear, encouraging, step-by-step action plan.
- **Visual Design:**
  - Horizontal track spanning `0%` → `100%` with a vertical marker anchored at **`75%` Requirement**.
  - Below `75%`: Displays **discrete numbered step chips** (one chip per consecutive class needed, capped cleanly with `+N more` above 12 classes) showing exact progress toward the `75%` mark.
  - At/above `75%`: Displays Emerald completion track + clear **safe-buffer pill** (*"You can miss up to X classes and remain eligible"*).
- **All 5 States:**
  1. `empty`: Zero classes held yet — calm track showing *"Classes haven't started for this course yet"*.
  2. `loading`: Neutral bar skeleton while lookup fetches.
  3. `error`: Clear bordered message explaining what happened (*"We couldn't find that USN"*) and what to do next (*"Double-check the format, e.g., SG23CSE001"*).
  4. `success`: Animated fill (`transform: scaleX(...)`), threshold marker, discrete class-step pills or safe-buffer badge.
  5. `offline`: Displays browser offline message *"You're offline — reconnect to refresh your latest attendance"*.
- **Mobile Layout (`375px`):** Step chips wrap cleanly into rows (`flex-wrap: wrap`, `gap: 6px`), minimum `32px` legible pills, zero horizontal scroll.
- **Dark-Mode Mapping:** Track `rgba(255,255,255,0.12)`, threshold line `#DFA839`, shortage fill `#FCA5A5` / amber `#FBBF24`, eligible fill `#34D399`.
- **`prefers-reduced-motion`:** Track renders at final width immediately with zero tween.

### 3.3 Empty States & Faculty First-Run Checklist
- **Purpose:** Replaces blank tables and dead-end screens with guided, actionable onboarding.
- **4-Step Guided Checklist** (rendered on Live Console when no sessions exist or setup is incomplete):
  1. **Create Course** → links to `/roster/` (marked complete when `course_count > 0`)
  2. **Import Roster** → links to `/roster/` (marked complete when `student_count > 0`)
  3. **Start Session** → opens New Session modal (marked complete when `session_count > 0`)
  4. **Open Projector** → links to `/projector/<id>/` (ready once a session exists)
- Each step renders an accessible icon (`circle` pending / `check-circle` complete), plain-language label, and single clear action button.
- **All 5 States:**
  1. `empty`: Full checklist displayed with the first incomplete step highlighted (`aria-current="step"`).
  2. `loading`: Action buttons enter zero-shift disabled spinner state while launching or fetching.
  3. `error`: Inline alert explaining what failed (e.g., *"No course assigned to your account yet"*) with link to resolve.
  4. `success`: Completed steps show Emerald check icon + strikethrough-muted text; once all 4 are done, checklist collapses smoothly behind the Live Console.
  5. `offline`: Banner states *"You appear offline — reconnect before starting a new session"*.
- **Mobile Layout (`375px`):** Stacked vertical step cards, full-width `44px` minimum tap targets.
- **Dark-Mode Mapping:** Pending card `--su-surface-subtle` (`#132844`), completed check `--su-success` (`#34D399`), active step border `--su-gold` (`#DFA839`).
- **`prefers-reduced-motion`:** No entrance bounce or check stroke animation.

---

## 4. Accessibility & Strict CSP Commitments
- Every status indicator uses **one unified Status Badge** (`semantic color + inline SVG icon + clear text label`).
- All interactive tap targets on mobile (`≤680px` / coarse pointer) enforce **`min-height: 44px`**.
- **Zero inline `<script>` bodies or `on*=` event attributes** after Phase 5 (compatible with `default-src 'self'`).
- **Student copy ban list:** No *"anti-proxy"*, *"device hash"*, *"token"*, or *"grace window"* anywhere in student-facing UI.
- **Projector QR guarantee:** Zero crossfades or blur transitions; next QR image preloads in memory via `new Image()` and swaps only after `onload`.
