import hashlib
import io
import socket

import qrcode
from django.conf import settings
from django.urls import reverse

from .models import AttendanceSession


def detect_local_ip() -> str:
    """Return the primary LAN IPv4 address, falling back cleanly when offline."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(0.5)
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


def get_client_ip(request) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "") or "127.0.0.1"


def build_device_hash(request, client_device_id: str = "") -> str:
    ua = request.META.get("HTTP_USER_AGENT", "")
    raw = f"{client_device_id.strip()}|{ua}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def build_checkin_url(request, session: AttendanceSession) -> str:
    """Build a LAN-reachable check-in URL matching the active server port."""
    path = reverse("student_checkin", kwargs={"token": session.qr_token})
    host = request.get_host()
    hostname = host.split(":")[0]
    port = request.get_port() if ":" in host else str(settings.SERVER_PORT)

    # Replace loopback hosts with detected LAN IP so phones on Wi-Fi can scan & open
    if hostname in ("127.0.0.1", "localhost", "0.0.0.0"):
        lan_ip = detect_local_ip()
        scheme = "https" if request.is_secure() else "http"
        return f"{scheme}://{lan_ip}:{port}{path}"

    return request.build_absolute_uri(path)


def generate_qr_png_bytes(url: str, fill_color: str = "#0B2545", back_color: str = "#FFFFFF") -> bytes:
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=12,
        border=2,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img = qr.make_image(fill_color=fill_color, back_color=back_color)
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


def sync_static_qr_file(url: str) -> None:
    """Keep FacultyView/static/FacultyView/qrcode.png refreshed for backwards compatibility."""
    target = settings.BASE_DIR / "FacultyView" / "static" / "FacultyView" / "qrcode.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(generate_qr_png_bytes(url))


def serialize_session_state(request, session: AttendanceSession) -> dict:
    session.refresh_token_if_needed()
    eligible_qs = list(session.course.eligible_students())
    records_qs = list(session.records.select_related("student", "student__s_branch").order_by("-marked_at"))
    records_by_roll = {r.student_id: r for r in records_qs}

    present_count = len(records_qs)
    total_eligible = len(eligible_qs)
    flagged_count = sum(1 for r in records_qs if r.is_flagged)
    pct = round((present_count / total_eligible) * 100, 1) if total_eligible else 0.0

    # Keep roster sorted logically while exposing latest check-ins for live ticker
    roster = []
    for student in eligible_qs:
        rec = records_by_roll.get(student.s_roll)
        roster.append(
            {
                "roll": student.s_roll,
                "name": student.full_name,
                "branch": student.s_branch.code,
                "year": student.s_year.year,
                "section": student.s_section.section,
                "present": rec is not None,
                "status": rec.status if rec else "absent",
                "method": rec.method if rec else None,
                "marked_at": rec.marked_at.strftime("%H:%M:%S") if rec else None,
                "is_flagged": rec.is_flagged if rec else False,
                "flag_reason": rec.flag_reason if rec else "",
                "ip_address": rec.ip_address if rec else "",
            }
        )

    recent = [
        {
            "roll": r.student.s_roll,
            "name": r.student.full_name,
            "marked_at": r.marked_at.strftime("%H:%M:%S"),
            "method": r.method,
            "is_flagged": r.is_flagged,
            "flag_reason": r.flag_reason,
        }
        for r in records_qs[:10]
    ]

    checkin_url = build_checkin_url(request, session)

    return {
        "session_id": str(session.id),
        "course_code": session.course.code,
        "course_name": session.course.name,
        "faculty_name": session.course.faculty_name,
        "room": session.room,
        "is_active": session.is_active,
        "started_at": session.started_at.strftime("%d %b %Y, %H:%M"),
        "ended_at": session.ended_at.strftime("%d %b %Y, %H:%M") if session.ended_at else None,
        "notes": session.notes,
        "qr_token": session.qr_token,
        "checkin_url": checkin_url,
        "rotate_interval_sec": session.rotate_interval_sec,
        "seconds_remaining": session.seconds_until_rotation(),
        "pin_code": session.pin_code if session.require_pin else "",
        "require_pin": session.require_pin,
        "block_duplicate_device": session.block_duplicate_device,
        "present_count": present_count,
        "absent_count": max(0, total_eligible - present_count),
        "total_eligible": total_eligible,
        "flagged_count": flagged_count,
        "percentage": pct,
        "roster": roster,
        "recent": recent,
    }
