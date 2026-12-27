import os
from datetime import timedelta
import random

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


class Command(BaseCommand):
    help = "Seed Sharnbasva University batch SG23CSE001–SG23CSE180, courses, faculty/admin accounts, and sessions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Remove existing students, sessions, and records before seeding fresh SG23CSE001–SG23CSE180 data.",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            AttendanceRecord.objects.all().delete()
            AttendanceSession.objects.all().delete()
            Course.objects.all().delete()
            Student.objects.all().delete()
            self.stdout.write("Cleared previous students, courses, sessions, and records.")

        # Accounts read passwords from env vars; refuse defaults when DEBUG is False
        User = get_user_model()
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

        # Exactly 180 CSE students: SG23CSE001 to SG23CSE180
        # Section A: 001–060 | Section B: 061–120 | Section C: 121–180
        rng = random.Random(2026)
        for num in range(1, 181):
            roll = f"SG23CSE{num:03d}"
            fname = FIRST_NAMES[(num - 1) % len(FIRST_NAMES)]
            lname = LAST_NAMES[((num - 1) * 7 + (num // len(FIRST_NAMES))) % len(LAST_NAMES)]
            if num <= 60:
                sec = sections["A"]
            elif num <= 120:
                sec = sections["B"]
            else:
                sec = sections["C"]

            Student.objects.update_or_create(
                s_roll=roll,
                defaults={
                    "s_fname": fname,
                    "s_lname": lname,
                    "email": f"{roll.lower()}@sharnbasvauniversity.edu.in",
                    "s_branch": branches["CSE"],
                    "s_year": years[3],
                    "s_section": sec,
                    "is_active": True,
                },
            )

        courses_data = [
            ("22CS51", "Database Management Systems", "Dr. Shivakumar M.", "faculty", branches["CSE"], years[3], sections["A"], 4),
            ("22CS52", "Operating Systems", "Prof. Rajeshwari K.", "lecturer", branches["CSE"], years[3], sections["A"], 4),
            ("22CS53", "Software Engineering & Testing", "Dr. Basavaraj P.", "faculty", branches["CSE"], years[3], sections["A"], 3),
            ("22CS51B", "Database Management Systems (Sec B)", "Prof. Anitha S.", "lecturer", branches["CSE"], years[3], sections["B"], 4),
            ("22CS51C", "Database Management Systems (Sec C)", "Prof. Mahesh R.", "faculty", branches["CSE"], years[3], sections["C"], 4),
        ]
        users_by_name = {u.username: u for u in User.objects.filter(username__in=("faculty", "lecturer"))}
        courses = {}
        for code, name, faculty_name, owner_username, branch, year, section, credits in courses_data:
            obj, _ = Course.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "faculty_name": faculty_name,
                    "faculty": users_by_name.get(owner_username),
                    "branch": branch,
                    "year": year,
                    "section": section,
                    "credits": credits,
                },
            )
            courses[code] = obj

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
                created_by="faculty",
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
                        marked_by="faculty" if method == "manual" else "qr-self",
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
            created_by="faculty",
            rotate_interval_sec=20,
            require_pin=True,
            pin_code="4826",
            notes="Unit 3 — Normalization & Indexing",
        )
        # Pre-check-in 18 students (plus 1 shared-device proxy alert demo)
        for i, student in enumerate(sec_a[:18]):
            is_proxy_demo = i == 17
            AttendanceRecord.objects.create(
                session=live_session,
                student=student,
                marked_at=now - timedelta(seconds=240 - i * 12),
                method="qr" if i not in (5, 11) else "manual",
                status="present",
                marked_by="faculty" if i in (5, 11) else "qr-self",
                ip_address=f"10.10.4.{10 + i}",
                device_hash="dev-sg23cse017" if is_proxy_demo else f"dev-{student.s_roll.lower()}",
                cookie_hash="ck-sg23cse017" if is_proxy_demo else f"ck-{student.s_roll.lower()}",
                is_flagged=is_proxy_demo,
                flag_reason=(
                    "Shared device detected with SG23CSE017"
                    if is_proxy_demo
                    else ""
                ),
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {Student.objects.count()} students (SG23CSE001–SG23CSE180), "
                f"{Course.objects.count()} courses, and {AttendanceSession.objects.count()} sessions."
            )
        )
