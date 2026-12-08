from django.contrib import admin

from .models import Attendance


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    """Django Admin configuration for Attendance."""

    list_display = (
        'id',
        'employee',
        'attendance_date',
        'status',
        'check_in',
        'check_out',
        'total_working_hours',
    )
    list_filter = ('status', 'attendance_date', 'employee__department')
    search_fields = (
        'employee__employee_id',
        'employee__first_name',
        'employee__last_name',
        'employee__email',
        'remarks',
    )
    ordering = ('-attendance_date', 'employee__last_name')
    list_select_related = ('employee', 'employee__department')
    readonly_fields = ('total_working_hours', 'created_at', 'updated_at')
    date_hierarchy = 'attendance_date'
    fieldsets = (
        ('Attendance Record', {
            'fields': ('employee', 'attendance_date', 'status', 'remarks'),
        }),
        ('Time Tracking', {
            'fields': ('check_in', 'check_out', 'total_working_hours'),
        }),
        ('Audit Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
