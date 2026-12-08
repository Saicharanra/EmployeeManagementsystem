from django.contrib import admin

from .models import Leave


@admin.register(Leave)
class LeaveAdmin(admin.ModelAdmin):
    """Django Admin configuration for Leave applications."""

    list_display = (
        'id',
        'employee',
        'leave_type',
        'start_date',
        'end_date',
        'duration_days',
        'status',
        'reviewed_by',
        'applied_at',
        'reviewed_at',
    )
    list_filter = ('status', 'leave_type', 'start_date', 'employee__department')
    search_fields = (
        'employee__employee_id',
        'employee__first_name',
        'employee__last_name',
        'employee__email',
        'reason',
        'review_comment',
    )
    ordering = ('-applied_at',)
    list_select_related = ('employee', 'reviewed_by')
    readonly_fields = ('applied_at', 'reviewed_at', 'updated_at')
    date_hierarchy = 'start_date'
    fieldsets = (
        ('Leave Application', {
            'fields': ('employee', 'leave_type', 'start_date', 'end_date', 'reason'),
        }),
        ('Review Audit Trail', {
            'fields': ('status', 'reviewed_by', 'review_comment', 'applied_at', 'reviewed_at', 'updated_at'),
        }),
    )
