import os
import random
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from FacultyView.models import (
    AttendanceRecord,
    AttendanceSession,
    Branch,
    Course,
    Section,
    Student,
    Year,
)

FIRST_NAMES = [
    "Aarav", "Abhishek", "Aditi", "Aditya", "Aishwarya", "Akash", "Akshata", "Amogh",
    "Ananya", "Anjali", "Anusha", "Arjun", "Ashwini", "Basavaraj", "Bhavana", "Chaitra",
    "Chetan", "Darshan", "Deepika", "Dhanush", "Divya", "Ganesh", "Gautam", "Gouri",
    "Harish", "Harshitha", "Hemant", "Ishwari", "Karthik", "Kavitha", "Kavya", "Keerthi",
    "Kiran", "Lakshmi", "Madhu", "Mahesh", "Manasa", "Manjunath", "Manoj", "Meghana",
    "Nandini", "Nikhil", "Nikita", "Nischith", "Pallavi", "Pavan", "Pooja", "Pradeep",
    "Pranav", "Prashanth", "Preeti", "Priya", "Rahul", "Rajesh", "Rakshitha", "Ramesh",
    "Rohan", "Rohini", "Sachin", "Sagar", "Sahana", "Sandeep", "Sanjay", "Santosh",
    "Sharan", "Shilpa", "Shreya", "Shruti", "Siddharth", "Sindhu", "Sneha", "Soumya",
    "Spoorthi", "Srujan", "Sudha", "Sujay", "Sumedh", "Sunitha", "Suresh", "Swathi",
    "Tanvi", "Tejas", "Uday", "Vaishnavi", "Varsha", "Varun", "Veena", "Vidya",
    "Vijay", "Vikram", "Vinayak", "Vinod", "Vishal", "Vivek", "Yash", "Yashaswini",
]

LAST_NAMES = [
    "Angadi", "Bhat", "Biradar", "Chavan", "Desai", "Deshmukh", "Goudar", "Gowda",
    "Gudi", "Hegde", "Hiremath", "Inamdar", "Jadhav", "Jain", "Joshi", "Kalburgi",
    "Kamate", "Kattimani", "Kori", "Kulkarni", "Mathapati", "Meti", "Naik", "Nimbargi",
    "Patil", "Pawar", "Pujar", "Rao", "Rathod", "Reddy", "Sagar", "Savadatti",
    "Shetty", "Shinde", "Teli", "Yadav",
]

# 3 Fixed Portable Faculty Accounts (used when --demo-fixed is passed with DEBUG=True)
FIXED_FACULTY_SPECS = [
    ("hod.cse", "SEED_HOD_PASSWORD", "SU@Hod2026!", "hod.cse@sharnbasvauniversity.edu.in", "Dr. Shivakumar", "M.", True, True, "HoD / Admin (Superuser)"),
    ("prof.rajeshwari", "SEED_PROF1_PASSWORD", "SU@Prof2026!", "rajeshwari.k@sharnbasvauniversity.edu.in", "Prof. Rajeshwari", "K.", True, False, "Faculty — OS & DBMS (Sec B)"),
    ("prof.kavitha", "SEED_PROF2_PASSWORD", "SU@Prof2026!", "kavitha.n@sharnbasvauniversity.edu.in", "Prof. Kavitha", "N.", True, False, "Faculty — DBMS (Sec C)"),
]


class Command(BaseCommand):
    help = "Seed Sharnbasva University batch SG23CSE001–SG23CSE180, courses, 3 fixed faculty accounts, linked student logins, and sessions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Remove existing students, sessions, and records before seeding fresh SG23CSE001–SG23CSE180 data.",
        )
        parser.add_argument(
            "--demo-fixed",
            action="store_true",
            help="Local DEBUG-only mode: seed 3 fixed portable faculty accounts + 180 linked student logins and write gitignored EXAM_CREDENTIALS_LOCAL.md.",
        )
        parser.add_argument(
            "--write-credentials",
            action="store_true",
            help="Write gitignored EXAM_CREDENTIALS_LOCAL.md containing local faculty and student credentials (DEBUG only).",
        )

    def handle(self, *args, **options):
        demo_fixed = bool(options["demo_fixed"])
        write_creds = bool(options["write_credentials"]) or (demo_fixed and settings.DEBUG)

        if demo_fixed and not settings.DEBUG:
            # Allow --demo-fixed in production ONLY if every password env var is explicitly supplied
            missing = [env for _, env, *_ in FIXED_FACULTY_SPECS if not os.environ.get(env, "").strip()]
            if not os.environ.get("SEED_STUDENT_PASS_PREFIX", "").strip():
                missing.append("SEED_STUDENT_PASS_PREFIX")
            if missing:
                raise CommandError(
                    f"--demo-fixed requires explicit env vars when DJANGO_DEBUG is False: {', '.join(missing)}"
                )

        if options["reset"]:
            AttendanceRecord.objects.all().delete()
            AttendanceSession.objects.all().delete()
            Course.objects.all().delete()
            Student.objects.all().delete()
            self.stdout.write("Cleared previous students, courses, sessions, and records.")

        User = get_user_model()
        faculty_cred_rows = []
        created_faculty_users = {}

        if demo_fixed:
            for username, env_key, demo_pw, email, fname, lname, is_staff, is_super, role in FIXED_FACULTY_SPECS:
                password = os.environ.get(env_key, "").strip()
                if not password:
                    if not settings.DEBUG:
                        raise CommandError(f"{env_key} must be set when DJANGO_DEBUG is False.")
                    password = demo_pw
                user, _ = User.objects.get_or_create(
                    username=username,
                    defaults={
                        "email": email,
                        "first_name": fname,
                        "last_name": lname,
                        "is_staff": is_staff,
                        "is_superuser": is_super,
                        "is_active": True,
                    },
                )
                user.email = email
                user.first_name = fname
                user.last_name = lname
                user.is_staff = is_staff
                user.is_superuser = is_super
                user.is_active = True
                user.set_password(password)
                user.save()
                created_faculty_users[username] = user
                faculty_cred_rows.append((username, password, f"{fname} {lname}", role, email))
            self.stdout.write(self.style.SUCCESS("3 fixed portable faculty accounts ready (hod.cse, prof.rajeshwari, prof.kavitha)."))
        else:
            # Strict env-var behavior for production / legacy invocations
            env_specs = [
                ("faculty", "SEED_FACULTY_PASSWORD", "faculty@sharnbasvauniversity.edu.in", "Dr. Shivakumar", "M.", True, True),
                ("admin", "SEED_ADMIN_PASSWORD", "admin@sharnbasvauniversity.edu.in", "University", "Admin", True, True),
                ("lecturer", "SEED_LECTURER_PASSWORD", "lecturer@sharnbasvauniversity.edu.in", "Prof. Rajeshwari", "K.", True, False),
            ]
            for username, env_key, email, fname, lname, is_staff, is_super in env_specs:
                password = os.environ.get(env_key, "").strip()
                if not password:
                    if not settings.DEBUG:
                        raise CommandError(
                            f"Environment variable {env_key} must be set when DJANGO_DEBUG is False."
                        )
                    password = os.urandom(12).hex()
                    self.stdout.write(
                        self.style.WARNING(f"DEBUG mode: generated ephemeral password for '{username}': {password}")
                    )
                user, created = User.objects.get_or_create(
                    username=username,
                    defaults={
                        "email": email,
                        "first_name": fname,
                        "last_name": lname,
                        "is_staff": is_staff,
                        "is_superuser": is_super,
                    },
                )
                if created or options["reset"]:
                    user.set_password(password)
                    user.email = email
                    user.first_name = fname
                    user.last_name = lname
                    user.is_staff = is_staff
                    user.is_superuser = is_super
                    user.save()
                created_faculty_users[username] = user
            self.stdout.write(self.style.SUCCESS("Staff accounts verified."))

        branches_data = [
            ("CSE", "Computer Science & Engineering"),
            ("AI&DS", "Artificial Intelligence & Data Science"),
            ("ECE", "Electronics & Communication Engineering"),
            ("EEE", "Electrical & Electronics Engineering"),
            ("ME", "Mechanical Engineering"),
            ("CIVIL", "Civil Engineering"),
            ("CSD", "Computer Science & Design"),
        ]
        branches = {}
        for code, name in branches_data:
            obj, _ = Branch.objects.update_or_create(code=code, defaults={"name": name})
            branches[code] = obj

        years = {}
        for y in range(1, 5):
            obj, _ = Year.objects.get_or_create(year=y)
            years[y] = obj

        sections = {}
        for s in ("A", "B", "C"):
            obj, _ = Section.objects.get_or_create(section=s)
            sections[s] = obj

        # 180 CSE students: SG23CSE001 to SG23CSE180 (Section A: 001–060, B: 061–120, C: 121–180)
        rng = random.Random(2026)
        student_pass_prefix = os.environ.get("SEED_STUDENT_PASS_PREFIX", "").strip()
        if not student_pass_prefix and demo_fixed and settings.DEBUG:
            student_pass_prefix = "SU@CSE"

        student_cred_rows = []
        students_to_link = []
        for num in range(1, 181):
            roll = f"SG23CSE{num:03d}"
            fname = FIRST_NAMES[(num - 1) % len(FIRST_NAMES)]
            lname = LAST_NAMES[((num - 1) * 7 + (num // len(FIRST_NAMES))) % len(LAST_NAMES)]
            email = f"{roll.lower()}@sharnbasvauniversity.edu.in"
            if num <= 60:
                sec = sections["A"]
            elif num <= 120:
                sec = sections["B"]
            else:
                sec = sections["C"]

            student, _ = Student.objects.update_or_create(
                s_roll=roll,
                defaults={
                    "s_fname": fname,
                    "s_lname": lname,
                    "email": email,
                    "s_branch": branches["CSE"],
                    "s_year": years[3],
                    "s_section": sec,
                    "is_active": True,
                },
            )
            if demo_fixed and student_pass_prefix:
                pw = f"{student_pass_prefix}{num:03d}!"
                students_to_link.append((student, roll, email, fname, lname, sec.section, pw))

        if students_to_link:
            existing_users = {
                u.username: u
                for u in User.objects.filter(username__in=[r[1] for r in students_to_link])
            }
            for student, roll, email, fname, lname, sec_code, pw in students_to_link:
                u = existing_users.get(roll)
                if u is None:
                    u = User(
                        username=roll,
                        email=email,
                        first_name=fname,
                        last_name=lname,
                        is_staff=False,
                        is_superuser=False,
                        is_active=True,
                    )
                    u.set_password(pw)
                    u.save()
                else:
                    changed = False
                    if u.is_staff or u.is_superuser:
                        u.is_staff = False
                        u.is_superuser = False
                        changed = True
                    if not u.check_password(pw):
                        u.set_password(pw)
                        changed = True
                    if u.email != email:
                        u.email = email
                        changed = True
                    if changed:
                        u.save()
                if student.user_id != u.id:
                    student.user = u
                    student.save(update_fields=["user"])
                student_cred_rows.append((roll, f"{fname} {lname}", f"CSE 3{sec_code}", email, pw))
            self.stdout.write(self.style.SUCCESS(f"Linked {len(students_to_link)} student login accounts (SG23CSE001–SG23CSE180)."))

        if demo_fixed:
            hod_user = created_faculty_users.get("hod.cse")
            prof1_user = created_faculty_users.get("prof.rajeshwari")
            prof2_user = created_faculty_users.get("prof.kavitha")
        else:
            hod_user = created_faculty_users.get("faculty")
            prof1_user = created_faculty_users.get("lecturer")
            prof2_user = created_faculty_users.get("faculty")

        courses_data = [
            ("22CS51", "Database Management Systems", "Dr. Shivakumar M.", hod_user, branches["CSE"], years[3], sections["A"], 4),
            ("22CS52", "Operating Systems", "Prof. Rajeshwari K.", prof1_user, branches["CSE"], years[3], sections["A"], 4),
            ("22CS53", "Software Engineering & Testing", "Dr. Basavaraj P.", hod_user, branches["CSE"], years[3], sections["A"], 3),
            ("22CS51B", "Database Management Systems (Sec B)", "Prof. Rajeshwari K.", prof1_user, branches["CSE"], years[3], sections["B"], 4),
            ("22CS51C", "Database Management Systems (Sec C)", "Prof. Kavitha N.", prof2_user, branches["CSE"], years[3], sections["C"], 4),
        ]
        courses = {}
        for code, name, faculty_name, owner_user, branch, year, section, credits in courses_data:
            obj, _ = Course.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "faculty_name": faculty_name,
                    "faculty": owner_user,
                    "branch": branch,
                    "year": year,
                    "section": section,
                    "credits": credits,
                },
            )
            courses[code] = obj

        if write_creds and settings.DEBUG and (faculty_cred_rows or student_cred_rows):
            out_path = Path(settings.BASE_DIR) / "EXAM_CREDENTIALS_LOCAL.md"
            lines = [
                "# Sharnbasva University — Real-Attend Local Exam Credentials",
                "",
                "> **LOCAL DEMO ONLY — GITIGNORED.** Do NOT commit this file to a public repository.",
                f"> Generated: `{timezone.localtime():%d %b %Y, %H:%M IST}`",
                "",
                "## 1. Fixed Portable Faculty Accounts (Work on ANY Computer)",
                "",
                "When the ZIP is extracted and launched via `start_real_attend.bat` (Windows) or `./start_real_attend.sh` (Linux/macOS), these 3 accounts are automatically created with identical credentials:",
                "",
                "| Username | Password | Name | Role | Owned Courses |",
                "| :--- | :--- | :--- | :--- | :--- |",
                "| `hod.cse` | `SU@Hod2026!` | Dr. Shivakumar M. | HoD / Admin (Superuser) | `22CS51`, `22CS53` + Faculty Approvals |",
                "| `prof.rajeshwari` | `SU@Prof2026!` | Prof. Rajeshwari K. | Faculty | `22CS52`, `22CS51B` |",
                "| `prof.kavitha` | `SU@Prof2026!` | Prof. Kavitha N. | Faculty | `22CS51C` |",
                "",
                "- **Faculty Login URL:** `http://127.0.0.1:8080/login/`",
                "- **Faculty Registration URL:** `http://127.0.0.1:8080/faculty/register/`",
                "- **HoD Approval Queue:** `http://127.0.0.1:8080/approvals/`",
                "",
                "## 2. Student Portal & All 180 Student Accounts (`SG23CSE001`–`SG23CSE180`)",
                "",
                "- **Student Portal Hub:** `http://127.0.0.1:8080/student/`",
                "- **Student Login URL:** `http://127.0.0.1:8080/student-login/`",
                "- **Student Registration URL:** `http://127.0.0.1:8080/student/register/`",
                "- **Password Pattern:** `SU@CSE<3-digit-roll>!` (e.g., `SG23CSE001` → `SU@CSE001!`, `SG23CSE180` → `SU@CSE180!`)",
                "",
                "| USN | Name | Section | Email | Password |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
            for roll, full_name, sec, email, pw in student_cred_rows:
                lines.append(f"| `{roll}` | {full_name} | {sec} | `{email}` | `{pw}` |")
            out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Wrote gitignored credentials sheet: {out_path}"))

        if AttendanceSession.objects.exists():
            self.stdout.write(
                self.style.SUCCESS(
                    f"Seeded {Student.objects.count()} students (SG23CSE001–SG23CSE180) and {Course.objects.count()} courses."
                )
            )
            return

        now = timezone.now()
        sec_a = list(courses["22CS51"].eligible_students())
        sec_b = list(courses["22CS51B"].eligible_students())
        sec_c = list(courses["22CS51C"].eligible_students())

        historical_specs = [
            ("22CS51", "LH-204", 12, sec_a, 0.87),
            ("22CS52", "LH-206", 10, sec_a, 0.78),
            ("22CS51B", "LH-208", 8, sec_b, 0.85),
            ("22CS51C", "Seminar Hall 1", 6, sec_c, 0.82),
            ("22CS53", "LH-204", 4, sec_a, 0.72),
            ("22CS51", "LH-204", 2, sec_a, 0.84),
        ]
        low_attendance_usns = {"SG23CSE013", "SG23CSE027", "SG23CSE049", "SG23CSE075", "SG23CSE140"}

        for code, room, days_ago, roster, target_ratio in historical_specs:
            start = now - timedelta(days=days_ago, hours=rng.randint(1, 5))
            session = AttendanceSession.objects.create(
                course=courses[code],
                room=room,
                started_at=start,
                expires_at=start + timedelta(minutes=50),
                ended_at=start + timedelta(minutes=50),
                is_active=False,
                created_by=hod_user.username if hod_user else "faculty",
                rotate_interval_sec=20,
                require_pin=True,
                pin_code=f"{rng.randint(1000, 9999)}",
            )
            for idx, student in enumerate(roster):
                chance = 0.25 if student.s_roll in low_attendance_usns else target_ratio
                if rng.random() <= chance:
                    method = "manual" if rng.random() < 0.08 else "qr"
                    status = "late" if rng.random() < 0.07 else "present"
                    AttendanceRecord.objects.create(
                        session=session,
                        student=student,
                        marked_at=start + timedelta(seconds=rng.randint(25, 480)),
                        method=method,
                        status=status,
                        marked_by=hod_user.username if (method == "manual" and hod_user) else "qr-self",
                        ip_address=f"10.10.2.{20 + (idx % 200)}",
                        device_hash=f"dev-{student.s_roll.lower()}",
                        cookie_hash=f"ck-{student.s_roll.lower()}",
                        is_flagged=False,
                    )

        # Active live session for Section A (SG23CSE001–SG23CSE060)
        live_session = AttendanceSession.objects.create(
            course=courses["22CS51"],
            room="LH-204 (Block B)",
            started_at=now - timedelta(minutes=4),
            expires_at=now + timedelta(minutes=46),
            is_active=True,
            created_by=hod_user.username if hod_user else "faculty",
            rotate_interval_sec=20,
            require_pin=True,
            pin_code="4826",
            notes="Unit 3 — Normalization & Indexing",
        )
        for i, student in enumerate(sec_a[:18]):
            is_proxy_demo = i == 17
            AttendanceRecord.objects.create(
                session=live_session,
                student=student,
                marked_at=now - timedelta(seconds=240 - i * 12),
                method="qr" if i not in (5, 11) else "manual",
                status="pending" if is_proxy_demo else "present",
                marked_by=hod_user.username if (i in (5, 11) and hod_user) else "qr-self",
                ip_address=f"10.10.4.{10 + i}",
                device_hash="dev-sg23cse017" if is_proxy_demo else f"dev-{student.s_roll.lower()}",
                cookie_hash="ck-sg23cse017" if is_proxy_demo else f"ck-{student.s_roll.lower()}",
                is_flagged=is_proxy_demo,
                flag_reason="Shared device detected with SG23CSE017" if is_proxy_demo else "",
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {Student.objects.count()} students (SG23CSE001–SG23CSE180), "
                f"{Course.objects.count()} courses, and {AttendanceSession.objects.count()} sessions."
            )
        )
