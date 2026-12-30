import base64
import binascii
import hashlib
import io
import ipaddress
import logging
import math
import socket
import uuid
from functools import wraps

import qrcode
from PIL import Image, ImageOps, UnidentifiedImageError
from django.conf import settings
from django.contrib.auth.views import redirect_to_login
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.http import HttpResponseForbidden, JsonResponse
from django.urls import reverse

from .models import AttendanceSession, AuditLog

logger = logging.getLogger(__name__)

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
ALLOWED_LEAVE_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def sanitize_image_file(uploaded_file, max_px: int = 640, max_bytes: int = 2 * 1024 * 1024) -> ContentFile:
    """Validate, EXIF-orient, resize, and re-encode an uploaded image to a clean JPEG."""
    if not uploaded_file:
        raise ValueError("No image file provided.")
    if uploaded_file.size > max_bytes:
        raise ValueError(f"Image must be smaller than {max_bytes // (1024 * 1024)} MB.")
    raw = uploaded_file.read()
    return _reencode_image_bytes(raw, max_px=max_px)


def decode_data_url_photo(data_url: str, max_px: int = 640, max_bytes: int = 2 * 1024 * 1024) -> ContentFile:
    """Decode a browser canvas data URL (data:image/jpeg;base64,...) into a sanitized JPEG ContentFile."""
    text = (data_url or "").strip()
    if not text.startswith("data:image/") or ";base64," not in text:
        raise ValueError("Invalid captured photo format.")
    _, b64_payload = text.split(";base64,", 1)
    if len(b64_payload) > int(max_bytes * 1.45):
        raise ValueError("Captured photo is too large. Please retake.")
    try:
        raw = base64.b64decode(b64_payload, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("Could not decode captured photo.") from exc
    if len(raw) > max_bytes:
        raise ValueError(f"Photo must be smaller than {max_bytes // (1024 * 1024)} MB.")
    return _reencode_image_bytes(raw, max_px=max_px)


def _reencode_image_bytes(raw: bytes, max_px: int = 640) -> ContentFile:
    try:
        with Image.open(io.BytesIO(raw)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_IMAGE_FORMATS:
                raise ValueError("Only JPG, PNG, or WebP images are supported.")
            if img.width < 64 or img.height < 64:
                raise ValueError("Image resolution is too low (minimum 64×64 pixels).")
            if img.width > 6000 or img.height > 6000:
                raise ValueError("Image dimensions are too large.")
            img = ImageOps.exif_transpose(img)
            if img.mode in ("RGBA", "LA", "P"):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                alpha = img.convert("RGBA").split()[-1]
                bg.paste(img.convert("RGB"), mask=alpha)
                img = bg
            elif img.mode != "RGB":
                img = img.convert("RGB")
            img.thumbnail((max_px, max_px), Image.Resampling.LANCZOS)
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=82, optimize=True)
            return ContentFile(out.getvalue(), name=f"{uuid.uuid4().hex}.jpg")
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc


def validate_leave_upload(uploaded_file, max_bytes: int = 5 * 1024 * 1024):
    """Validate Leave/OD supporting document by extension AND magic bytes; re-encode images."""
    if not uploaded_file:
        return None
    if uploaded_file.size > max_bytes:
        raise ValueError("Supporting document must be 5 MB or smaller.")
    name = (uploaded_file.name or "").lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in ALLOWED_LEAVE_EXTENSIONS:
        raise ValueError("Only PDF, JPG, or PNG files are allowed.")
    head = uploaded_file.read(16)
    uploaded_file.seek(0)
    if ext == ".pdf":
        if not head.startswith(b"%PDF-"):
            raise ValueError("File claims to be PDF but does not have a valid PDF header.")
        return uploaded_file
    # Re-encode JPG/PNG via Pillow to strip EXIF and block polyglot payloads
    return sanitize_image_file(uploaded_file, max_px=1600, max_bytes=max_bytes)


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return great-circle distance in meters between two GPS coordinates."""
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return round(2 * r * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 1)


def attendance_recovery_plan(attended: int, total: int, threshold_pct: int = 75) -> dict:
    """Exact integer arithmetic for threshold recovery / safe buffer (no float rounding drift)."""
    if total <= 0:
        return {"percentage": 100.0, "is_shortage": False, "classes_needed": 0, "safe_to_miss": 0}
    pct = round((attended / total) * 100, 1)
    # Exact check: attended * 100 < threshold_pct * total
    if attended * 100 < threshold_pct * total:
        # (attended + k) * 100 >= threshold_pct * (total + k)
        # => k * (100 - threshold_pct) >= threshold_pct * total - 100 * attended
        num = threshold_pct * total - 100 * attended
        den = 100 - threshold_pct
        needed = (num + den - 1) // den  # exact integer ceiling
        return {"percentage": pct, "is_shortage": True, "classes_needed": max(0, needed), "safe_to_miss": 0}
    # Exact safe buffer: attended * 100 >= threshold_pct * (total + b)
    # => b <= (100 * attended - threshold_pct * total) // threshold_pct
    bunk = (100 * attended - threshold_pct * total) // threshold_pct
    return {"percentage": pct, "is_shortage": False, "classes_needed": 0, "safe_to_miss": max(0, bunk)}


def log_audit(request, action: str, target: str = "", details: str = "") -> None:
    """Append an immutable institutional audit log entry."""
    try:
        actor = request.user.username if getattr(request, "user", None) and request.user.is_authenticated else "anonymous"
        AuditLog.objects.create(
            actor=actor,
            action=action[:60],
            target=str(target)[:120],
            details=str(details)[:320],
            ip_address=get_client_ip(request),
        )
    except Exception:
        logger.exception("Failed to write AuditLog entry for action=%s target=%s", action, target)


def detect_local_ip() -> str:
    """Return the cached primary LAN IPv4 address (60s TTL), falling back cleanly offline."""
    cached = cache.get("su_local_lan_ip")
    if cached:
        return cached
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(0.4)
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
    except OSError:
        try:
            ip = socket.gethostbyname(socket.gethostname())
        except OSError:
            ip = "127.0.0.1"
    finally:
        sock.close()
    cache.set("su_local_lan_ip", ip, timeout=60)
    return ip


def csv_safe(value) -> str:
    """Prevent Excel/Sheets CSV formula injection (CWE-1236)."""
    text = str(value if value is not None else "")
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{text}"
    return text


def staff_required(view_func):
    """Require an authenticated staff/faculty user and prevent caching of sensitive views."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
        if not request.user.is_staff:
            return HttpResponseForbidden("Faculty access required.")
        response = view_func(request, *args, **kwargs)
        response["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        return response
    return _wrapped


def api_staff_required(view_func):
    """Require an authenticated staff/faculty user for JSON/media API endpoints."""
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Authentication required."}, status=401)
        if not request.user.is_staff:
            return JsonResponse({"error": "Faculty privileges required."}, status=403)
        return view_func(request, *args, **kwargs)
    return _wrapped


def _valid_ip(candidate: str) -> str:
    try:
        return str(ipaddress.ip_address(candidate.strip()))
    except ValueError:
        return ""


def get_client_ip(request) -> str:
    """Extract client IP safely honoring TRUSTED_PROXY_COUNT hops from X-Forwarded-For."""
    trusted_hops = int(getattr(settings, "TRUSTED_PROXY_COUNT", 0))
    remote = _valid_ip(request.META.get("REMOTE_ADDR") or "") or "127.0.0.1"
    if trusted_hops <= 0:
        return remote
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if not xff:
        return remote
    chain = [v for part in xff.split(",") if (v := _valid_ip(part))]
    if not chain:
        return remote
    # Take the IP immediately preceding our trusted proxy hops (resistant to left-most spoofing)
    idx = max(0, len(chain) - trusted_hops)
    return chain[idx]


def login_rate_limit_key(username: str, ip_address: str) -> str:
    return f"su_login_fail:{hash_value(username.lower())}:{hash_value(ip_address)}"


def is_login_locked(username: str, ip_address: str) -> tuple[bool, int]:
    max_attempts = getattr(settings, "LOGIN_MAX_ATTEMPTS", 5)
    lockout = getattr(settings, "LOGIN_LOCKOUT_SECONDS", 300)
    data = cache.get(login_rate_limit_key(username, ip_address))
    if data and data.get("count", 0) >= max_attempts:
        return True, lockout
    ip_data = cache.get(f"su_login_ip_fail:{hash_value(ip_address)}")
    if ip_data and ip_data.get("count", 0) >= max_attempts * 4:
        return True, lockout
    return False, 0


def record_login_failure(username: str, ip_address: str) -> int:
    lockout = getattr(settings, "LOGIN_LOCKOUT_SECONDS", 300)
    key = login_rate_limit_key(username, ip_address)
    data = cache.get(key) or {"count": 0}
    data["count"] += 1
    cache.set(key, data, timeout=lockout)

    ip_key = f"su_login_ip_fail:{hash_value(ip_address)}"
    ip_data = cache.get(ip_key) or {"count": 0}
    ip_data["count"] += 1
    cache.set(ip_key, ip_data, timeout=lockout)
    return data["count"]


def clear_login_failures(username: str, ip_address: str) -> None:
    cache.delete(login_rate_limit_key(username, ip_address))


def get_or_issue_device_cookie(request) -> tuple[str, bool]:
    """Return signed browser cookie value and whether it is newly issued."""
    cookie_name = "su_dev_id"
    existing = request.get_signed_cookie(cookie_name, default=None, salt="su-device-salt")
    if existing:
        return existing, False
    return uuid.uuid4().hex, True


def attach_device_cookie(response, cookie_value: str) -> None:
    response.set_signed_cookie(
        "su_dev_id",
        cookie_value,
        salt="su-device-salt",
        max_age=60 * 60 * 24 * 180,
        httponly=True,
        samesite="Lax",
        secure=not settings.DEBUG,
    )


def build_device_hash(request, client_device_id: str = "") -> str:
    ua = request.META.get("HTTP_USER_AGENT", "")
    raw = f"{client_device_id.strip()}|{ua}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def hash_value(val: str) -> str:
    return hashlib.sha256(val.encode("utf-8")).hexdigest()[:32]


def pin_rate_limit_key(session_id, identifier: str) -> str:
    return f"su_pin_fail:{session_id}:{hash_value(identifier.upper())}"


def pin_session_limit_key(session_id) -> str:
    return f"su_pin_session_fail:{session_id}"


def is_pin_locked(session_id, identifier: str) -> tuple[bool, int]:
    max_attempts = getattr(settings, "PIN_MAX_ATTEMPTS", 5)
    session_max = getattr(settings, "PIN_SESSION_MAX_FAILURES", 25)
    lockout = getattr(settings, "PIN_LOCKOUT_SECONDS", 300)

    data = cache.get(pin_rate_limit_key(session_id, identifier))
    if data and data.get("count", 0) >= max_attempts:
        return True, lockout
    s_data = cache.get(pin_session_limit_key(session_id))
    if s_data and s_data.get("count", 0) >= session_max:
        return True, lockout
    return False, 0


def record_pin_failure(session_id, identifier: str) -> int:
    lockout = getattr(settings, "PIN_LOCKOUT_SECONDS", 300)
    key = pin_rate_limit_key(session_id, identifier)
    data = cache.get(key) or {"count": 0}
    data["count"] += 1
    cache.set(key, data, timeout=lockout)

    s_key = pin_session_limit_key(session_id)
    s_data = cache.get(s_key) or {"count": 0}
    s_data["count"] += 1
    cache.set(s_key, s_data, timeout=lockout)
    return data["count"]


def clear_pin_failures(session_id, identifier: str) -> None:
    cache.delete(pin_rate_limit_key(session_id, identifier))


def build_checkin_url(request, session: AttendanceSession) -> str:
    """Build check-in URL: PUBLIC_BASE_URL (https) in prod, request host fallback, LAN IP only in DEBUG."""
    path = reverse("student_checkin", kwargs={"token": session.qr_token})
    public_base = getattr(settings, "PUBLIC_BASE_URL", "").rstrip("/")
    if public_base:
        return f"{public_base}{path}"

    host = request.get_host()
    if ":" in host:
        hostname, port = host.rsplit(":", 1)
    else:
        hostname, port = host, str(settings.SERVER_PORT)

    if settings.DEBUG and hostname in ("127.0.0.1", "localhost", "0.0.0.0"):
        lan_ip = detect_local_ip()
        scheme = "https" if request.is_secure() else "http"
        return f"{scheme}://{lan_ip}:{port}{path}"

    return request.build_absolute_uri(path)


def generate_qr_png_bytes(url: str, fill_color: str = "#0B2545", back_color: str = "#FFFFFF", cache_token: str = "") -> bytes:
    """Cache QR PNG strictly keyed on the token (+ colors) so hosts don't bloat cache."""
    key_id = cache_token or hash_value(url)
    cache_key = f"su_qr_token:{key_id}:{fill_color}:{back_color}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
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
    data = buffer.getvalue()
    cache.set(cache_key, data, timeout=120)
    return data


def sync_static_qr_file(url: str) -> None:
    """Deprecated no-op: live QR PNGs must never be exposed in public /static/."""
    return None


def calculate_absence_streak(session_ids_ordered: list, attended_session_ids: set) -> int:
    """Count consecutive most-recent missed sessions for a student."""
    streak = 0
    for sid in session_ids_ordered:
        if sid in attended_session_ids:
            break
        streak += 1
    return streak


def compute_anomaly_score(record) -> int:
    """Weighted 0–100 proxy risk score from real verification signals."""
    if not record or not record.is_flagged:
        return 0
    reason = (record.flag_reason or "").lower()
    score = 20
    if "shared device" in reason:
        score += 50
    if "outside classroom radius" in reason:
        score += 45
    if "low gps accuracy" in reason:
        score += 20
    if "same ip" in reason:
        score += 20
    if "not provided" in reason:
        score += 15
    return min(100, score)


def risk_tier(percentage: float, total_classes: int, streak: int = 0) -> str:
    """Multi-tiered retention risk classification."""
    if total_classes == 0:
        return "healthy"
    if percentage < 65 or streak >= 4:
        return "critical"
    if percentage < 75 or streak >= 3:
        return "at_risk"
    if percentage < 85:
        return "watch"
    return "healthy"


def user_owns_session(user, session: AttendanceSession) -> bool:
    """Superusers may access all sessions; staff lecturers only their owned courses."""
    if user.is_superuser:
        return True
    if session.course.faculty_id is None:
        return False
    return session.course.faculty_id == user.id


def user_owns_course(user, course) -> bool:
    if user.is_superuser:
        return True
    if course.faculty_id is None:
        return False
    return course.faculty_id == user.id


def serialize_session_state(request, session: AttendanceSession) -> dict:
    session.refresh_token_if_needed()
    eligible_qs = list(session.course.eligible_students())
    records_qs = list(session.records.select_related("student", "student__s_branch").order_by("-marked_at"))
    records_by_roll = {r.student_id: r for r in records_qs}

    # Exclude pending (unconfirmed flagged) records from attendance percentage
    confirmed_statuses = ("present", "late", "excused")
    present_count = sum(1 for r in records_qs if r.status in confirmed_statuses)
    pending_count = sum(1 for r in records_qs if r.status == "pending")
    total_eligible = len(eligible_qs)
    flagged_count = sum(1 for r in records_qs if r.is_flagged)
    pct = round((present_count / total_eligible) * 100, 1) if total_eligible else 0.0

    roster = []
    for student in eligible_qs:
        rec = records_by_roll.get(student.s_roll)
        is_confirmed = rec is not None and rec.status in confirmed_statuses
        roster.append(
            {
                "roll": student.s_roll,
                "name": student.full_name,
                "branch": student.s_branch.code,
                "year": student.s_year.year,
                "section": student.s_section.section,
                "present": is_confirmed,
                "status": rec.status if rec else "absent",
                "method": rec.method if rec else None,
                "marked_by": rec.marked_by if rec else "",
                "marked_at": rec.marked_at.strftime("%H:%M:%S") if rec else None,
                "is_flagged": rec.is_flagged if rec else False,
                "flag_reason": rec.flag_reason if rec else "",
                "ip_address": rec.ip_address if rec else "",
                "distance_m": rec.distance_m if rec else None,
                "anomaly_score": compute_anomaly_score(rec),
                "has_photo": bool(student.profile_photo),
                "photo_url": reverse("serve_student_photo", args=[student.s_roll]) if student.profile_photo else "",
                "has_selfie": bool(rec and rec.verification_photo),
                "selfie_url": reverse("serve_record_selfie", args=[rec.receipt_code]) if (rec and rec.verification_photo) else "",
                "receipt_code": str(rec.receipt_code) if rec else "",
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

    # Arrival curve: per-minute confirmed/pending check-in counts from existing marked_at (no new DB fields)
    minute_buckets: dict[str, int] = {}
    for r in records_qs:
        if r.marked_at:
            mk = r.marked_at.strftime("%H:%M")
            minute_buckets[mk] = minute_buckets.get(mk, 0) + 1
    arrival_curve = [
        {"minute": m, "count": minute_buckets[m]}
        for m in sorted(minute_buckets.keys())
    ]

    return {
        "session_id": str(session.id),
        "course_code": session.course.code,
        "course_name": session.course.name,
        "faculty_name": session.course.faculty_name,
        "room": session.room,
        "is_active": session.is_active,
        "started_at": session.started_at.strftime("%d %b %Y, %H:%M"),
        "ended_at": session.ended_at.strftime("%d %b %Y, %H:%M") if session.ended_at else None,
        "seconds_until_expiry": session.seconds_until_expiry(),
        "notes": session.notes,
        "qr_token": session.qr_token,
        "checkin_url": checkin_url,
        "rotate_interval_sec": session.rotate_interval_sec,
        "seconds_remaining": session.seconds_until_rotation(),
        "pin_code": session.pin_code if (session.require_pin and session.is_active) else "",
        "require_pin": session.require_pin,
        "block_duplicate_device": session.block_duplicate_device,
        "enable_geofence": session.enable_geofence,
        "geofence_radius_m": session.geofence_radius_m,
        "enforce_geofence": session.enforce_geofence,
        "require_selfie": session.require_selfie,
        "present_count": present_count,
        "pending_count": pending_count,
        "absent_count": max(0, total_eligible - present_count),
        "total_eligible": total_eligible,
        "has_roster": total_eligible > 0,
        "flagged_count": flagged_count,
        "percentage": pct,
        "arrival_curve": arrival_curve,
        "roster": roster,
        "recent": recent,
    }
