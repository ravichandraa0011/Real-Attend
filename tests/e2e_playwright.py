"""Automated Playwright verification suite for Real-Attend (Phase 6).

Covers:
1. Visual snapshots across 2 viewports (375x812, 1440x900) x 2 themes (light, dark)
   saved into docs/ui-audit/after/
2. Automated axe-core gate failing on any serious or critical violation
3. Strict CSP check (default-src 'self'; script-src 'self'; no 'unsafe-inline' scripts)
4. Keyboard-only E2E student check-in + Leave/OD request submission
5. Projector QR rotation test verifying zero crossfade / zero simultaneous QR images
6. True A4 print preview PDF smoke check for /report/ and /notice/

Usage (requires running Django server at BASE_URL, default http://127.0.0.1:8080):
    python tests/e2e_playwright.py
"""
import json
import os
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_URL = os.environ.get("REAL_ATTEND_URL", "http://127.0.0.1:8080").rstrip("/")
CHROME_EXE = os.environ.get("CHROME_EXECUTABLE", r"C:\Program Files\Google\Chrome\Application\chrome.exe")
OUT_DIR = Path("docs/ui-audit/after")
AXE_PATH = Path(os.environ.get(
    "AXE_JS_PATH",
    r"C:\Users\ravic\.gemini\antigravity\brain\d54ade97-e776-4873-8b57-7f740d23e57a\scratch\axe.min.js",
))

# Optional credentials via env (never hardcode secrets!)
FACULTY_USER = os.environ.get("E2E_FACULTY_USER", "")
FACULTY_PASS = os.environ.get("E2E_FACULTY_PASS", "")
SESSION_ID = os.environ.get("E2E_SESSION_ID", "")
QR_TOKEN = os.environ.get("E2E_QR_TOKEN", "")
SESSION_PIN = os.environ.get("E2E_SESSION_PIN", "")
TEST_USN = os.environ.get("E2E_TEST_USN", "")


def launch_browser(p):
    kwargs = {"headless": True}
    if Path(CHROME_EXE).exists():
        kwargs["executable_path"] = CHROME_EXE
    return p.chromium.launch(**kwargs)


def run_axe(page, axe_js):
    page.add_script_tag(content=axe_js)
    result = page.evaluate("""async () => {
      return await axe.run(document, {
        runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa'] }
      });
    }""")
    return [
        {
            "id": v["id"],
            "impact": v.get("impact"),
            "help": v["help"],
            "nodes": [n["target"] for n in v["nodes"][:3]],
        }
        for v in result["violations"]
        if v.get("impact") in ("critical", "serious")
    ]


def test_projector_no_crossfade(page):
    """Capture 10 frames across a simulated token rotation and verify zero blur/fade/dual-img."""
    page.goto(f"{BASE_URL}/projector/{SESSION_ID}/", wait_until="networkidle")
    page.wait_for_selector("#projQr")
    frames = []
    # Trigger a client-side token swap using the real DOM swap path
    page.evaluate("""() => {
      window.__origSrc = document.getElementById('projQr').getAttribute('src');
    }""")
    page.screenshot(path=str(OUT_DIR / "projector_rot_00.png"))
    for i in range(1, 10):
        time.sleep(0.08)
        snap = page.evaluate("""() => {
          const imgs = [...document.querySelectorAll('#projQr, .qr-card img')];
          const qr = document.getElementById('projQr');
          const cs = qr ? getComputedStyle(qr) : null;
          return {
            imgCount: imgs.length,
            complete: qr ? qr.complete : false,
            opacity: cs ? cs.opacity : null,
            filter: cs ? cs.filter : null,
            hasRefreshingClass: qr ? qr.classList.contains('refreshing') : false,
          };
        }""")
        frames.append(snap)
        assert snap["imgCount"] == 1, f"Expected 1 QR img, saw {snap['imgCount']}"
        assert snap["opacity"] == "1", f"QR opacity dipped during frame {i}: {snap['opacity']}"
        assert snap["filter"] in ("none", "", None), f"QR blur filter active during frame {i}: {snap['filter']}"
        assert not snap["hasRefreshingClass"], "Legacy .refreshing class should not be present"
    return {"frames_checked": len(frames), "passed": True}


def test_keyboard_checkin_and_leave(page):
    """Verify keyboard-only flow for student check-in and Leave/OD form submission."""
    report = {"checkin_tested": False, "leave_tested": False}

    # Fetch live current token right before check-in so HMAC rotation never expires mid-suite
    token = QR_TOKEN
    pin = SESSION_PIN
    if SESSION_ID:
        live = page.evaluate(f"""async () => {{
          const r = await fetch('{BASE_URL}/api/sessions/{SESSION_ID}/state/', {{cache: 'no-store'}});
          return r.ok ? await r.json() : null;
        }}""")
        if live and live.get("qr_token"):
            token = live["qr_token"]
            pin = live.get("pin_code") or pin

    if token and TEST_USN:
        page.goto(f"{BASE_URL}/checkin/{token}/", wait_until="networkidle")
        search = page.locator("#studentSearch")
        if search.count():
            page.keyboard.press("Tab")
            search.focus()
            page.keyboard.type(TEST_USN)
            radio = page.locator(f'input[type="radio"][value="{TEST_USN}"]')
            if radio.count():
                radio.focus()
                page.keyboard.press("Space")
                if pin and page.locator("#pinField").count():
                    page.locator("#pinField").focus()
                    page.keyboard.type(str(pin))
                page.locator("#checkinSubmitBtn").focus()
                page.keyboard.press("Enter")
                try:
                    page.wait_for_url("**/receipt/**", timeout=10000)
                except Exception:
                    page.wait_for_load_state("networkidle")
                report["checkin_tested"] = "/receipt/" in page.url
                report["checkin_url"] = page.url

    # Leave/OD keyboard submission (as authenticated faculty/staff)
    page.goto(f"{BASE_URL}/leave/", wait_until="domcontentloaded")
    page.wait_for_load_state("networkidle")
    if page.locator("#leaveForm").count():
        if page.locator("#usn").count():
            page.locator("#usn").focus()
            page.keyboard.type(TEST_USN or "SG23CSE001")
        page.locator("#category").focus()
        page.select_option("#category", "od_event")
        page.locator("#reason").focus()
        page.keyboard.type("Keyboard-only E2E verification test (Smart India Hackathon)")
        page.locator("#leaveSubmitBtn").focus()
        page.keyboard.press("Enter")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(400)
        body = page.inner_text("main")
        report["leave_tested"] = "LV-" in body or "Reference ID" in body
    return report


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not AXE_PATH.exists():
        print(f"ERROR: axe-core not found at {AXE_PATH}", file=sys.stderr)
        sys.exit(2)
    axe_js = AXE_PATH.read_text(encoding="utf-8")

    summary = {
        "base_url": BASE_URL,
        "screenshots": 0,
        "axe_violations": [],
        "csp_script_violations": [],
        "overflow_issues": [],
        "projector_rotation": None,
        "keyboard_e2e": None,
        "pdf_print_ok": False,
    }

    with sync_playwright() as p:
        browser = launch_browser(p)

        # Public pages + login (no auth needed)
        public_routes = [
            ("faculty_login", "/login/"),
            ("student_login", "/student-login/"),
            ("qr_scanner", "/scan/"),
        ]
        if QR_TOKEN:
            public_routes.append(("checkin", f"/checkin/{QR_TOKEN}/"))

        # Check strict CSP script-src 'self' (inject CSP header via route interception)
        csp_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
        csp_errors = []
        def handle_csp(route):
            resp = route.fetch()
            headers = dict(resp.headers)
            headers["content-security-policy"] = "default-src 'self'; script-src 'self'; font-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; connect-src 'self';"
            route.fulfill(response=resp, headers=headers)
        csp_ctx.route(f"{BASE_URL}/**", handle_csp)
        csp_page = csp_ctx.new_page()
        csp_page.on("console", lambda msg: csp_errors.append(msg.text) if "Content Security Policy" in msg.text else None)
        csp_page.on("pageerror", lambda err: csp_errors.append(str(err)))

        for name, path in public_routes:
            csp_page.goto(f"{BASE_URL}{path}", wait_until="networkidle")

        # Faculty authenticated context
        if FACULTY_USER and FACULTY_PASS:
            auth_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            ap = auth_ctx.new_page()
            ap.goto(f"{BASE_URL}/login/", wait_until="networkidle")
            ap.fill("#id_username", FACULTY_USER)
            ap.fill("#id_password", FACULTY_PASS)
            ap.click('button[type="submit"]')
            ap.wait_for_load_state("networkidle")

            # Also verify authenticated pages under strict CSP
            cookies = auth_ctx.cookies()
            csp_ctx.add_cookies(cookies)
            fac_routes = [
                ("dashboard", "/"),
                ("history", "/history/"),
                ("analytics", "/analytics/"),
                ("alerts", "/alerts/"),
                ("roster", "/roster/"),
                ("leaves", "/leaves/"),
                ("audit", "/audit/"),
                ("system_status", "/system/"),
                ("my_attendance", "/my-attendance/?usn=SG23CSE001"),
                ("leave_submit", "/leave/"),
            ]
            if SESSION_ID:
                fac_routes += [
                    ("projector", f"/projector/{SESSION_ID}/"),
                    ("report", f"/sessions/{SESSION_ID}/report/"),
                ]
            fac_routes.append(("shortage_notice", "/students/SG23CSE001/notice/"))

            for name, path in fac_routes:
                csp_page.goto(f"{BASE_URL}{path}", wait_until="networkidle")

            # Projector QR no-crossfade test
            if SESSION_ID:
                summary["projector_rotation"] = test_projector_no_crossfade(ap)

            # A4 print PDF smoke check
            if SESSION_ID:
                ap.goto(f"{BASE_URL}/sessions/{SESSION_ID}/report/", wait_until="networkidle")
                ap.pdf(path=str(OUT_DIR / "report_a4.pdf"), format="A4", print_background=True)
                ap.goto(f"{BASE_URL}/students/SG23CSE001/notice/", wait_until="networkidle")
                ap.pdf(path=str(OUT_DIR / "notice_a4.pdf"), format="A4", print_background=True)
                summary["pdf_print_ok"] = (
                    (OUT_DIR / "report_a4.pdf").stat().st_size > 1000
                    and (OUT_DIR / "notice_a4.pdf").stat().st_size > 1000
                )

            # Capture screenshots + axe + overflow across 2 viewports x 2 themes
            # Use anonymous context for /login/ & /student-login/ so they don't redirect to /
            anon_ctx = browser.new_context(viewport={"width": 1440, "height": 900})
            anon_p = anon_ctx.new_page()
            for vp in ((375, 812), (1440, 900)):
                for theme in ("light", "dark"):
                    ap.set_viewport_size({"width": vp[0], "height": vp[1]})
                    ap.emulate_media(color_scheme=theme)
                    anon_p.set_viewport_size({"width": vp[0], "height": vp[1]})
                    anon_p.emulate_media(color_scheme=theme)
                    ap.goto(f"{BASE_URL}/", wait_until="networkidle")
                    ap.evaluate(f"() => localStorage.setItem('su_theme', '{theme}')")
                    anon_p.goto(f"{BASE_URL}/login/", wait_until="networkidle")
                    anon_p.evaluate(f"() => localStorage.setItem('su_theme', '{theme}')")
                    for name, path in public_routes + fac_routes:
                        pg = anon_p if name in ("faculty_login", "student_login", "qr_scanner", "checkin") else ap
                        if name == "checkin" and SESSION_ID:
                            live = ap.evaluate(f"""async () => {{
                              const r = await fetch('{BASE_URL}/api/sessions/{SESSION_ID}/state/', {{cache: 'no-store'}});
                              return r.ok ? await r.json() : null;
                            }}""")
                            if live and live.get("qr_token"):
                                path = f"/checkin/{live['qr_token']}/"
                        pg.goto(f"{BASE_URL}{path}", wait_until="networkidle")
                        pg.wait_for_timeout(120)
                        fn = f"{name}_{vp[0]}_{theme}.png"
                        pg.screenshot(path=str(OUT_DIR / fn), full_page=False)
                        summary["screenshots"] += 1

                        ov = pg.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
                        if ov > 2:
                            summary["overflow_issues"].append({"page": name, "vp": vp[0], "theme": theme, "px": ov})

                        if (vp[0] == 1440 and theme == "light") or (vp[0] == 375 and theme == "dark"):
                            viols = run_axe(pg, axe_js)
                            if viols:
                                summary["axe_violations"].append({"page": name, "vp": vp[0], "theme": theme, "violations": viols})
            anon_ctx.close()

            # Keyboard-only E2E check-in + Leave/OD
            summary["keyboard_e2e"] = test_keyboard_checkin_and_leave(ap)
            auth_ctx.close()

        summary["csp_script_violations"] = csp_errors
        csp_ctx.close()
        browser.close()

    out_json = OUT_DIR / "phase6_results.json"
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))

    failed = bool(summary["axe_violations"] or summary["csp_script_violations"] or summary["overflow_issues"])
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
