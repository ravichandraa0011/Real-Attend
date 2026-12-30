"""Centralized user-facing UI strings for Real-Attend (Sharnbasva University).

All student-facing messages use plain, supportive language without security
jargon (no "anti-proxy", "device hash", "token", "grace window", or "HMAC").
Every error states what happened and what to do next.
"""

UI_STRINGS = {
    # Student status & error states (what happened + what to do next)
    "qr_invalid_title": "Attendance link not found",
    "qr_invalid_message": (
        "This code does not match an active class right now. "
        "Scan the latest code shown on the classroom screen."
    ),
    "qr_expired_title": "QR code expired",
    "qr_expired_message": (
        "This QR code has refreshed. Ask your faculty to show the newest QR "
        "and scan it again."
    ),
    "session_closed_title": "Session has ended",
    "session_closed_message": (
        "Attendance for {course_code} — {course_name} has ended. "
        "Speak with {faculty_name} if you need to be added."
    ),
    "submitted_title": "Attendance recorded",
    "submitted_message": (
        "Your attendance is saved to Sharnbasva University records. "
        "You may safely close this page."
    ),
    "pin_locked": (
        "Too many incorrect PIN attempts. Wait {seconds} seconds and try again."
    ),
    "pin_wrong_remaining": (
        "That classroom PIN didn't match. Check the screen and try again "
        "({remaining} attempt{plural} left)."
    ),
    "pin_wrong_locked": (
        "Too many incorrect PIN attempts. Check-in is paused for {seconds} "
        "seconds — try again when the timer ends."
    ),
    "roll_missing": "Select your name and USN from the list before submitting.",
    "not_enrolled": (
        "Your USN is not enrolled in this course section. Ask your faculty to check your roster."
    ),
    "device_already_used": (
        "This device has already been used to mark attendance for this class. "
        "Ask your faculty for help if you are sharing a device."
    ),
    "gps_missing_config": (
        "Classroom coordinates are not configured yet. Ask your faculty to mark you present."
    ),
    "gps_low_accuracy": (
        "GPS accuracy too low (±{accuracy} m). "
        "Move near a window or open area, then tap Retry Location."
    ),
    "gps_outside_room": (
        "You appear to be {distance} m away from the classroom (limit: {limit} m). "
        "Move inside the room and tap Retry Location."
    ),
    "gps_invalid": (
        "We could not read your location. Tap Retry Location and try again."
    ),
    "gps_required": (
        "Location access is required to check in for this class. "
        "Allow location permission in your browser settings and tap Retry Location."
    ),
    "gps_requesting": "Requesting location...",
    "gps_good_signal": "Good signal (±{accuracy} m accuracy)",
    "gps_weak_signal": "Weak signal (±{accuracy} m) — step near a window and retry.",
    "gps_denied_short": "Permission denied — location is needed to confirm you are in class.",

    # Scanner & Leave/OD plain-language messages
    "scanner_heading": "Scan classroom QR code",
    "scanner_blocked_link": (
        "That link is not a classroom attendance code. Scan the QR on the projector screen."
    ),
    "scanner_verified": "QR recognized — opening check-in...",
    "scanner_camera_hint": "Point your camera at the classroom screen.",
    "scanner_camera_denied": (
        "Camera permission was blocked. Allow camera access in your browser or paste the link below."
    ),
    "scanner_no_https": (
        "Live camera scanning needs HTTPS or localhost. Use your phone camera app or paste the link below."
    ),
    "leave_missing_student": (
        "No active student profile was found for {identifier}. Check your USN or ask your coordinator."
    ),
    "leave_missing_reason": "Add a brief reason so your faculty can review your request.",
    "leave_medical_doc_required": (
        "Medical leave requests need a doctor's note or prescription (PDF, JPG, or PNG, max 5 MB)."
    ),
    "leave_doc_too_large": "That file is larger than 5 MB. Compress it or choose a smaller file.",
    "leave_submitted": (
        "Request submitted for {usn}. Reference ID: {ref_id}. Your faculty will review it shortly."
    ),

    # Receipt & Projector classroom copy
    "receipt_heading": "Attendance Verified",
    "receipt_saved_note": "Saved to the official class register. You may safely close this tab.",
    "receipt_masked_label": "Student ID (masked)",
    "checkin_step_confirm": "3. Confirm your check-in",
    "projector_room_title": "The Room Fills Up",
    "projector_room_privacy": "Anonymous live headcount — no names, USNs, or seat positions are displayed.",
    "projector_timer_active": "QR refreshes in {seconds}s",
    "projector_timer_closed": "Session closed",
    "projector_timer_static": "Static QR",

    # Faculty concise operational copy
    "login_locked": "Too many failed sign-in attempts. Try again in {seconds} seconds.",
    "login_invalid": "Username or password did not match. Verify your credentials and try again.",
    "empty_checklist_title": "Welcome to Real-Attend",
    "empty_checklist_sub": "Complete these four steps to launch your first live classroom session.",
    "bulk_undo_marked": "Marked all students present.",
    "bulk_undo_cleared": "Session marks cleared.",
    "bulk_flags_cleared": "Review flags cleared and logged.",
    "bulk_reason_required": "Enter a reason to resolve review flags.",
    "footer_verified": "Verified classroom attendance",
}
