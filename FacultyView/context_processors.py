from django.conf import settings

from .ui_strings import UI_STRINGS


def institution_context(request):
    return {
        "institution_name": settings.INSTITUTION_NAME,
        "institution_short": settings.INSTITUTION_SHORT,
        "institution_location": settings.INSTITUTION_LOCATION,
        "institution_portal_title": settings.INSTITUTION_PORTAL_TITLE,
        "attendance_min_threshold": settings.ATTENDANCE_MIN_THRESHOLD,
        "ui_strings": UI_STRINGS,
    }
