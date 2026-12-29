import csv
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from FacultyView.management.commands.create_demo_accounts import generate_readable_password
from FacultyView.models import Student


class Command(BaseCommand):
    help = (
        "Rotate every linked Student.user password to a random 10-character password "
        "from the unambiguous create_demo_accounts alphabet and write ONLY to "
        "gitignored local_secrets/student_credentials.csv."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--confirm",
            action="store_true",
            help="Required safety flag to confirm rotating student passwords.",
        )

    def handle(self, *args, **options):
        if not options["confirm"]:
            raise CommandError("Refusing to rotate passwords without --confirm.")

        secrets_dir = Path(settings.BASE_DIR) / "local_secrets"
        secrets_dir.mkdir(parents=True, exist_ok=True)
        out_path = secrets_dir / "student_credentials.csv"

        students = list(
            Student.objects.select_related("user")
            .filter(user__isnull=False)
            .order_by("s_roll")
        )

        rows = []
        for student in students:
            new_pw = generate_readable_password(10)
            user = student.user
            user.set_password(new_pw)
            user.save(update_fields=["password"])
            rows.append((student.s_roll, student.full_name, new_pw))

        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["usn", "full_name", "password"])
            writer.writerows(rows)

        # Print file path and count ONLY — NEVER print any password!
        self.stdout.write(f"Rotated {len(rows)} student passwords. Saved to: {out_path}")
