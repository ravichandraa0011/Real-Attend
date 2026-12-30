from django.contrib import admin

from .models import (
    AcademicTerm,
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Branch,
    Course,
    FacultyApplication,
    Holiday,
    InterventionNote,
    LeaveRequest,
    Section,
    Student,
    TimetableSlot,
    Year,
)

admin.site.site_header = "Sharnbasva University — Attendance Admin"
admin.site.site_title = "SU Attendance Administration"
admin.site.index_title = "Academic Roster, Courses & Attendance Management"


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")


@admin.register(Year)
class YearAdmin(admin.ModelAdmin):
    list_display = ("year",)


@admin.register(Section)
class SectionAdmin(admin.ModelAdmin):
    list_display = ("section",)


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ("s_roll", "full_name", "s_branch", "s_year", "s_section", "is_active")
    list_filter = ("s_branch", "s_year", "s_section", "is_active")
    search_fields = ("s_roll", "s_fname", "s_lname", "email")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "faculty_name", "term", "min_percent", "branch", "year", "section", "credits")
    list_filter = ("term", "branch", "year", "section")
    search_fields = ("code", "name", "faculty_name")


@admin.register(AcademicTerm)
class AcademicTermAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "start_date", "end_date", "is_current")
    list_filter = ("is_current",)
    search_fields = ("code", "name")


@admin.register(TimetableSlot)
class TimetableSlotAdmin(admin.ModelAdmin):
    list_display = ("course", "day_of_week", "start_time", "end_time", "room")
    list_filter = ("day_of_week", "course__branch")
    search_fields = ("course__code", "room")


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("date", "name", "term", "is_university_wide")
    list_filter = ("is_university_wide", "term")
    search_fields = ("name",)


@admin.register(AttendanceSession)
class AttendanceSessionAdmin(admin.ModelAdmin):
    list_display = ("course", "room", "started_at", "expires_at", "is_active", "present_count", "require_pin", "created_by")
    list_filter = ("is_active", "course__branch", "require_pin")
    readonly_fields = ("id", "qr_token", "previous_qr_token", "token_rotated_at")


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ("student", "session", "marked_at", "method", "status", "marked_by", "distance_m", "is_flagged")
    list_filter = ("method", "status", "is_flagged", "session__course")
    search_fields = ("student__s_roll", "student__s_fname", "student__s_lname")
    readonly_fields = ("receipt_code",)


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ("student", "leave_date", "category", "status", "reviewed_by", "created_at")
    list_filter = ("status", "category")
    search_fields = ("student__s_roll", "student__s_fname", "reason")


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "action", "target", "ip_address")
    list_filter = ("action", "actor")
    search_fields = ("actor", "action", "target", "details")
    readonly_fields = ("actor", "action", "target", "details", "ip_address", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(InterventionNote)
class InterventionNoteAdmin(admin.ModelAdmin):
    list_display = ("student", "channel", "author", "follow_up_date", "resolved", "created_at")
    list_filter = ("channel", "resolved")
    search_fields = ("student__s_roll", "note")


@admin.register(FacultyApplication)
class FacultyApplicationAdmin(admin.ModelAdmin):
    list_display = ("full_name", "department", "employee_id", "status", "reviewed_by", "created_at")
    list_filter = ("status", "department")
    search_fields = ("full_name", "employee_id", "user__username")
