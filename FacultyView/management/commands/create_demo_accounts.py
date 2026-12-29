import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from FacultyView.models import Course, Student

# Exactly 3 non-superuser faculty accounts (is_staff=True, is_superuser=False)
DEMO_FACULTY_SPECS = [
    (
        "hod.cse",
        "DEMO_HOD_PASSWORD",
        "hod.cse@sharnbasvauniversity.edu.in",
        "Dr. Shivakumar",
        "M.",
        ["22CS51", "22CS53"],
    ),
    (
        "prof.rajeshwari",
        "DEMO_PROF1_PASSWORD",
        "rajeshwari.k@sharnbasvauniversity.edu.in",
        "Prof. Rajeshwari",
        "K.",
        ["22CS52", "22CS51B"],
    ),
    (
        "prof.kavitha",
        "DEMO_PROF2_PASSWORD",
        "kavitha.n@sharnbasvauniversity.edu.in",
        "Prof. Kavitha",
        "N.",
        ["22CS51C"],
    ),
]


class Command(BaseCommand):
    help = (
        "Provision exactly 3 non-superuser faculty accounts (is_staff=True, is_superuser=False) "
        "and linked student logins. Passwords come from env vars or random generation written ONLY to "
        "gitignored local_secrets/DEMO_CREDENTIALS.md."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-passwords",
            action="store_true",
            help="Rotate passwords for existing demo accounts and rewrite local_secrets/DEMO_CREDENTIALS.md.",
        )
        parser.add_argument(
            "--skip-students",
            action="store_true",
            help="Provision only the 3 faculty accounts without modifying student User links.",
        )

    def handle(self, *args, **options):
        reset_pw = bool(options["reset_passwords"])
        skip_students = bool(options["skip_students"])

        if not settings.DEBUG:
            missing = [env for _, env, *_ in DEMO_FACULTY_SPECS if not os.environ.get(env, "").strip()]
            if missing:
                raise CommandError(
                    f"Missing required environment variables when DJANGO_DEBUG is False: {', '.join(missing)}"
                )

        User = get_user_model()
        faculty_rows = []
        faculty_users = {}

        for username, env_key, email, fname, lname, course_codes in DEMO_FACULTY_SPECS:
            env_pw = os.environ.get(env_key, "").strip()
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    "email": email,
                    "first_name": fname,
                    "last_name": lname,
                    "is_staff": True,
                    "is_superuser": False,
                    "is_active": True,
                },
            )
            password = ""
            if env_pw:
                password = env_pw
            elif created or reset_pw:
                password = secrets.token_urlsafe(12)

            user.email = email
            user.first_name = fname
            user.last_name = lname
            user.is_staff = True
            user.is_superuser = False  # Enforce least privilege: all 3 faculty are non-superusers
            user.is_active = True
            if password:
                user.set_password(password)
            user.save()

            if course_codes:
                Course.objects.filter(code__in=course_codes).update(
                    faculty=user, faculty_name=f"{fname} {lname}"
                )

            faculty_users[username] = user
            faculty_rows.append((username, password or "(unchanged — use --reset-passwords)", f"{fname} {lname}", email, ", ".join(course_codes)))

        student_rows = []
        if not skip_students:
            prefix = os.environ.get("DEMO_STUDENT_PASSWORD_PREFIX", "").strip()
            for student in Student.objects.filter(is_active=True).order_by("s_roll"):
                roll = student.s_roll
                stu_pw = f"{prefix}{roll[-3:]}!" if prefix else ""
                u = student.user
                created = False
                if u is None:
                    u = User.objects.filter(username=roll).first()
                if u is None:
                    if not stu_pw:
                        stu_pw = secrets.token_urlsafe(9)
                    u = User.objects.create_user(
                        username=roll,
                        email=student.email or f"{roll.lower()}@sharnbasvauniversity.edu.in",
                        password=stu_pw,
                        first_name=student.s_fname[:30],
                        last_name=student.s_lname[:30],
                        is_staff=False,
                        is_superuser=False,
                        is_active=True,
                    )
                    created = True
                else:
                    changed = False
                    if u.is_staff or u.is_superuser:
                        u.is_staff = False
                        u.is_superuser = False
                        changed = True
                    if reset_pw or (prefix and stu_pw):
                        if not stu_pw:
                            stu_pw = secrets.token_urlsafe(9)
                        u.set_password(stu_pw)
                        changed = True
                    if changed:
                        u.save()
                if student.user_id != u.id:
                    student.user = u
                    student.save(update_fields=["user"])
                student_rows.append((roll, student.full_name, stu_pw or "(unchanged)"))

        # Write credentials strictly to gitignored local_secrets/
        secrets_dir = Path(settings.BASE_DIR) / "local_secrets"
        secrets_dir.mkdir(parents=True, exist_ok=True)
        out_path = secrets_dir / "DEMO_CREDENTIALS.md"
        if any(not p.startswith("(") for _, p, *_ in faculty_rows) or not out_path.exists():
            lines = [
                "# Sharnbasva University — Real-Attend Local Demo Credentials",
                "",
                "> **GITIGNORED — NEVER COMMIT THIS FILE.**",
                f"> Generated: `{timezone.localtime():%d %b %Y, %H:%M IST}`",
                "",
                "## Faculty Accounts (all `is_staff=True`, `is_superuser=False`)",
                "",
                "| Username | Password | Name | Email | Owned Courses |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
            for u, p, full, email, courses in faculty_rows:
                lines.append(f"| `{u}` | `{p}` | {full} | `{email}` | `{courses}` |")
            if student_rows:
                lines.extend([
                    "",
                    "## Student Accounts",
                    "",
                    "| USN | Name | Password |",
                    "| :--- | :--- | :--- |",
                ])
                for roll, full, p in student_rows:
                    lines.append(f"| `{roll}` | {full} | `{p}` |")
            out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Wrote local credentials to {out_path} (gitignored)."))

        self.stdout.write(
            self.style.SUCCESS(
                f"Provisioned {len(faculty_rows)} non-superuser faculty accounts and {len(student_rows)} student links."
            )
        )
