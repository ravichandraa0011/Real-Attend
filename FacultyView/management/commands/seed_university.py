from datetime import timedelta
import random

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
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


class Command(BaseCommand):
    help = "Seed realistic Sharnbasva University departments, courses, students, faculty login, and sample sessions."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Remove existing attendance records and sessions before seeding.",
        )

    def handle(self, *args, **options):
        if options["reset"]:
            AttendanceRecord.objects.all().delete()
            AttendanceSession.objects.all().delete()
            self.stdout.write("Cleared previous sessions and records.")

        # Ensure a faculty staff account exists for local demo / exam evaluation
        User = get_user_model()
        faculty_user, created = User.objects.get_or_create(
            username="faculty",
            defaults={
                "email": "faculty@sharnbasvauniversity.edu.in",
                "first_name": "Dr. Shivakumar",
                "last_name": "M.",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created or options["reset"]:
            faculty_user.set_password("SU@Faculty2026")
            faculty_user.is_staff = True
            faculty_user.is_superuser = True
            faculty_user.save()
            self.stdout.write(
                self.style.WARNING(
                    "Demo faculty account ready -> username: faculty | password: SU@Faculty2026 (change in production)"
                )
            )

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

        cse_students = [
            ("3SU22CS001", "Aarav", "Deshmukh"),
            ("3SU22CS002", "Ananya", "Kulkarni"),
            ("3SU22CS003", "Basavaraj", "Patil"),
            ("3SU22CS004", "Bhavana", "Reddy"),
            ("3SU22CS005", "Chetan", "Hiremath"),
            ("3SU22CS006", "Divya", "Shetty"),
            ("3SU22CS007", "Ganesh", "Naik"),
            ("3SU22CS008", "Harshitha", "Rao"),
            ("3SU22CS009", "Karthik", "Joshi"),
            ("3SU22CS010", "Kavya", "Biradar"),
            ("3SU22CS011", "Mahesh", "Gowda"),
            ("3SU22CS012", "Meghana", "Savadatti"),
            ("3SU22CS013", "Nikhil", "Kalburgi"),
            ("3SU22CS014", "Pooja", "Angadi"),
            ("3SU22CS015", "Pranav", "Mathapati"),
            ("3SU22CS016", "Rakshitha", "Chavan"),
            ("3SU22CS017", "Rohan", "Desai"),
            ("3SU22CS018", "Shruti", "Pujar"),
        ]

        aids_students = [
            ("3SU22AD001", "Aditya", "Hegde"),
            ("3SU22AD002", "Aishwarya", "Kamate"),
            ("3SU22AD003", "Darshan", "Meti"),
            ("3SU22AD004", "Keerthi", "Sagar"),
            ("3SU22AD005", "Manoj", "Goudar"),
            ("3SU22AD006", "Nandini", "Kori"),
            ("3SU22AD007", "Sanjay", "Rathod"),
            ("3SU22AD008", "Sneha", "Teli"),
        ]

        ece_students = [
            ("3SU22EC001", "Akash", "Bhat"),
            ("3SU22EC002", "Deepika", "Gudi"),
            ("3SU22EC003", "Gautam", "Inamdar"),
            ("3SU22EC004", "Priya", "Jain"),
            ("3SU22EC005", "Sagar", "Kattimani"),
            ("3SU22EC006", "Varsha", "Nimbargi"),
        ]

        for roll, fname, lname in cse_students:
            Student.objects.update_or_create(
                s_roll=roll,
                defaults={
                    "s_fname": fname,
                    "s_lname": lname,
                    "email": f"{roll.lower()}@sharnbasvauniversity.edu.in",
                    "s_branch": branches["CSE"],
                    "s_year": years[3],
                    "s_section": sections["A"],
                    "is_active": True,
                },
            )

        for roll, fname, lname in aids_students:
            Student.objects.update_or_create(
                s_roll=roll,
                defaults={
                    "s_fname": fname,
                    "s_lname": lname,
                    "email": f"{roll.lower()}@sharnbasvauniversity.edu.in",
                    "s_branch": branches["AI&DS"],
                    "s_year": years[3],
                    "s_section": sections["A"],
                    "is_active": True,
                },
            )

        for roll, fname, lname in ece_students:
            Student.objects.update_or_create(
                s_roll=roll,
                defaults={
                    "s_fname": fname,
                    "s_lname": lname,
                    "email": f"{roll.lower()}@sharnbasvauniversity.edu.in",
                    "s_branch": branches["ECE"],
                    "s_year": years[3],
                    "s_section": sections["A"],
                    "is_active": True,
                },
            )

        courses_data = [
            ("22CS51", "Database Management Systems", "Dr. Shivakumar M.", branches["CSE"], years[3], sections["A"], 4),
            ("22CS52", "Operating Systems", "Prof. Rajeshwari K.", branches["CSE"], years[3], sections["A"], 4),
            ("22CS53", "Software Engineering & Testing", "Dr. Basavaraj P.", branches["CSE"], years[3], sections["A"], 3),
            ("22AD51", "Machine Learning Foundations", "Dr. Anitha S.", branches["AI&DS"], years[3], sections["A"], 4),
            ("22EC51", "Embedded Systems Design", "Prof. Mahesh R.", branches["ECE"], years[3], sections["A"], 3),
        ]
        courses = {}
        for code, name, faculty, branch, year, section, credits in courses_data:
            obj, _ = Course.objects.update_or_create(
                code=code,
                defaults={
                    "name": name,
                    "faculty_name": faculty,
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
                    f"Seeded {Student.objects.count()} students and {Course.objects.count()} courses."
                )
            )
            return

        rng = random.Random(2026)
        now = timezone.now()
        cse_roster = list(courses["22CS51"].eligible_students())
        aids_roster = list(courses["22AD51"].eligible_students())

        historical_specs = [
            ("22CS51", "LH-204", 12, cse_roster, 0.88),
            ("22CS52", "LH-206", 10, cse_roster, 0.78),
            ("22CS51", "LH-204", 8, cse_roster, 0.92),
            ("22AD51", "AI-Lab 2", 6, aids_roster, 0.88),
            ("22CS53", "Seminar Hall 1", 4, cse_roster, 0.72),
            ("22CS51", "LH-204", 2, cse_roster, 0.83),
        ]
        low_attendance_usns = {"3SU22CS013", "3SU22CS017"}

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
                        ip_address=f"10.10.2.{20 + idx}",
                        device_hash=f"dev-{student.s_roll.lower()}",
                        cookie_hash=f"ck-{student.s_roll.lower()}",
                        is_flagged=False,
                    )

        # One active live session (open for 50 min from now) for instant demo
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
        for i, student in enumerate(cse_roster[:7]):
            is_proxy_demo = i == 6
            AttendanceRecord.objects.create(
                session=live_session,
                student=student,
                marked_at=now - timedelta(seconds=220 - i * 28),
                method="qr" if i != 5 else "manual",
                status="present",
                marked_by="faculty" if i == 5 else "qr-self",
                ip_address=f"10.10.4.{10 + i}",
                device_hash="dev-3su22cs006" if is_proxy_demo else f"dev-{student.s_roll.lower()}",
                cookie_hash="ck-3su22cs006" if is_proxy_demo else f"ck-{student.s_roll.lower()}",
                is_flagged=is_proxy_demo,
                flag_reason=(
                    "Shared device detected with 3SU22CS006"
                    if is_proxy_demo
                    else ""
                ),
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {Branch.objects.count()} branches, {Course.objects.count()} courses, "
                f"{Student.objects.count()} students, and {AttendanceSession.objects.count()} sessions."
            )
        )
