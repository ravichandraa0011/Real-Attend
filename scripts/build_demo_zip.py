#!/usr/bin/env python3
"""
Build a clean, portable Real-Attend demo ZIP package.

Excludes:
  - .git/
  - local_secrets/
  - db.sqlite3 (recipient runs migrate + seed + create_demo_accounts)
  - __pycache__/, *.pyc, *.pyo
  - .env, .env.*
  - docs/ui-audit/, media/, exports/, .venv/, venv/, node_modules/
  - runtime qrcode.png and EXAM_CREDENTIALS_LOCAL.md

Adds:
  - DEMO_GUIDE.txt (run steps + the 3 faculty usernames/passwords read ONLY from
    local_secrets/ or environment variables — NEVER hardcoded in source).

Usage:
  python scripts/build_demo_zip.py
  python scripts/build_demo_zip.py --output ../Real-Attend-Demo.zip
"""

import argparse
import os
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

EXCLUDED_DIRS = {
    ".git",
    "local_secrets",
    "__pycache__",
    ".venv",
    "venv",
    "node_modules",
    "media",
    "exports",
    "staticfiles",
}
EXCLUDED_FILES = {
    "db.sqlite3",
    "db.sqlite3-journal",
    ".env",
    "qrcode.png",
    "EXAM_CREDENTIALS_LOCAL.md",
    "DEMO_GUIDE.txt",
}


def should_skip(rel: Path) -> bool:
    parts = set(rel.parts)
    if parts & EXCLUDED_DIRS:
        return True
    if len(rel.parts) >= 2 and rel.parts[0] == "docs" and rel.parts[1] == "ui-audit":
        return True
    name = rel.name
    if name in EXCLUDED_FILES:
        return True
    if name.startswith(".env.") and name != ".env.example":
        return True
    if rel.suffix in {".pyc", ".pyo"}:
        return True
    return False


def load_three_faculty_logins() -> list[tuple[str, str]]:
    """Read the 3 faculty logins from env vars or gitignored local_secrets/DEMO_CREDENTIALS.md."""
    specs = [
        ("hod.cse", "DEMO_HOD_PASSWORD"),
        ("prof.rajeshwari", "DEMO_PROF1_PASSWORD"),
        ("prof.kavitha", "DEMO_PROF2_PASSWORD"),
    ]
    found: dict[str, str] = {}
    for uname, env_key in specs:
        val = os.environ.get(env_key, "").strip()
        if val:
            found[uname] = val

    creds_file = ROOT / "local_secrets" / "DEMO_CREDENTIALS.md"
    if creds_file.is_file():
        text = creds_file.read_text(encoding="utf-8")
        for uname, _ in specs:
            if uname in found:
                continue
            m = re.search(rf"\|\s*`{re.escape(uname)}`\s*\|\s*`([^`]+)`\s*\|", text)
            if m and not m.group(1).startswith("("):
                found[uname] = m.group(1)

    return [
        (uname, found.get(uname, "<generated on recipient PC by create_demo_accounts>"))
        for uname, _ in specs
    ]


def build_demo_guide(faculty_logins: list[tuple[str, str]]) -> str:
    lines = [
        "================================================================",
        "  Sharnbasva University — Real-Attend Smart QR Attendance",
        "  Portable Demo Guide",
        "================================================================",
        "",
        "1. REQUIREMENTS",
        "   - Python 3.11+ (free & open-source)",
        "",
        "2. QUICK START (Windows)",
        "   Double-click: start_real_attend.bat",
        "",
        "   OR MANUAL STEPS (Windows / Linux / macOS):",
        "     python -m venv .venv",
        "     # Windows: .venv\\Scripts\\activate   |   Linux/macOS: source .venv/bin/activate",
        "     pip install -r requirements.txt",
        "     # Set DJANGO_DEBUG=True, DJANGO_SESSION_COOKIE_SECURE=False, DJANGO_CSRF_COOKIE_SECURE=False",
        "     python manage.py createcachetable",
        "     python manage.py migrate",
        "     python manage.py seed_university",
        "     python manage.py create_demo_accounts",
        "     python manage.py runserver 0.0.0.0:8080",
        "",
        "3. OPEN IN BROWSER",
        "   Faculty Console : http://127.0.0.1:8080/login/",
        "   Student Portal  : http://127.0.0.1:8080/student/",
        "   Camera Scanner  : http://127.0.0.1:8080/scan/",
        "",
        "4. THREE FACULTY LOGINS (all non-superuser staff accounts)",
    ]
    for uname, pw in faculty_logins:
        lines.append(f"   - {uname:<18} / {pw}")
    lines.extend([
        "",
        "   Note: When passwords are not pre-filled above, check",
        "   local_secrets/DEMO_CREDENTIALS.md created on first run.",
        "",
        "5. SECURITY NOTE",
        "   - db.sqlite3, .env, and local_secrets/ are intentionally excluded.",
        "   - Always set DJANGO_DEBUG=False and a unique DJANGO_SECRET_KEY in production.",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a clean Real-Attend demo ZIP package.")
    parser.add_argument(
        "--output",
        default=str(ROOT.parent.parent / "Real-Attend-Demo-Packaged.zip"),
        help="Destination ZIP path.",
    )
    args = parser.parse_args()
    out_path = Path(args.output).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    prefix = Path("Real-Attend-Demo")
    included: list[str] = []

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(ROOT.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(ROOT)
            if should_skip(rel):
                continue
            arcname = prefix / rel
            zf.write(path, arcname)
            included.append(str(rel).replace("\\", "/"))

        guide = build_demo_guide(load_three_faculty_logins())
        zf.writestr(str(prefix / "DEMO_GUIDE.txt"), guide)
        included.append("DEMO_GUIDE.txt (generated)")

    print(f"Built {out_path} ({out_path.stat().st_size / 1024:.1f} KB, {len(included)} files)")
    print("Included files:")
    for item in included:
        print(f"  - {item}")


if __name__ == "__main__":
    main()
