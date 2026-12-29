import os
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from FacultyView.models import Course, Student

# Unambiguous readable alphabet (excludes 0/O/1/l/I)
PASSWORD_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789"


def generate_readable_password(length: int = 10) -> str:
    return "".join(secrets.choice(PASSWORD_ALPHABET) for _ in range(length))


# Exactly 3 faculty accounts (non-superuser by default ONLY on creation; existing flags preserved)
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
        "Provision 3 faculty accounts (non-superuser on initial create; existing users never lose "
        "is_superuser or is_staff) and linked student logins. Passwords come from env vars or random "
        "generation written ONLY to gitignored local_secrets/DEMO_CREDENTIALS.md."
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
                password = generate_readable_password(12)

            # Never overwrite is_staff / is_superuser on existing users
            user.email = email
            user.first_name = fname
            user.last_name = lname
            if password:
                user.set_password(password)
            user.save()

            if course_codes:
                Course.objects.filter(code__in=course_codes).update(
                    faculty=user, faculty_name=f"{fname} {lname}"
                )

            faculty_rows.append((username, password or "(unchanged — use --reset-passwords)", f"{fname} {lname}", email, ", ".join(course_codes)))

        student_rows = []
        if not skip_students:
            prefix = os.environ.get("DEMO_STUDENT_PASSWORD_PREFIX", "").strip()
            for student in Student.objects.filter(is_active=True).order_by("s_roll"):
                roll = student.s_roll
                stu_pw = f"{prefix}{roll[-3:]}!" if prefix else ""
                u = student.user
                if u is None:
                    u = User.objects.filter(username=roll).first()
                if u is None:
                    if not stu_pw:
                        stu_pw = generate_readable_password(10)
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
                else:
                    changed = False
                    if reset_pw or (prefix and stu_pw):
                        if not stu_pw:
                            stu_pw = generate_readable_password(10)
                        u.set_password(stu_pw)
                        changed = True
                    if changed:
                        u.save()
                if student.user_id != u.id:
                    student.user = u
                    student.save(update_fields=["user"])
                student_rows.append((roll, student.full_name, stu_pw or "(unchanged)"))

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
                "## Faculty Accounts",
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
                f"Provisioned {len(faculty_rows)} faculty accounts and {len(student_rows)} student links."
            )
        )
