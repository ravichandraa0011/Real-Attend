from datetime import timedelta

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils import timezone

from FacultyView.models import AttendanceRecord


class Command(BaseCommand):
    help = (
        "Find (and optionally delete) expired check-in verification photos older than "
        "PHOTO_RETENTION_DAYS (default 180). Runs in DRY-RUN mode unless --delete is passed."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--days",
            type=int,
            default=None,
            help="Override PHOTO_RETENTION_DAYS cutoff.",
        )
        parser.add_argument(
            "--delete",
            action="store_true",
            help="Actually delete expired photo files and clear DB references (default is dry-run).",
        )

    def handle(self, *args, **options):
        days = options["days"] if options["days"] is not None else int(getattr(settings, "PHOTO_RETENTION_DAYS", 180))
        cutoff = timezone.now() - timedelta(days=days)
        do_delete = bool(options["delete"])

        qs = AttendanceRecord.objects.filter(
            marked_at__lt=cutoff
        ).exclude(verification_photo="").exclude(verification_photo__isnull=True)

        count = qs.count()
        if not do_delete:
            self.stdout.write(
                f"[DRY-RUN] Found {count} expired verification photo(s) older than {days} days. Pass --delete to remove."
            )
            return

        deleted = 0
        for rec in qs.iterator():
            if rec.verification_photo:
                rec.verification_photo.delete(save=False)
                rec.verification_photo = None
                rec.save(update_fields=["verification_photo"])
                deleted += 1

        self.stdout.write(f"Deleted {deleted} expired verification photo(s) older than {days} days.")
