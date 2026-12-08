from django.contrib import admin

from .models import Employee, EmployeeProfile


class EmployeeProfileInline(admin.StackedInline):
    """Inline editor for personal profile details on the Employee admin page."""

    model = EmployeeProfile
    extra = 0
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Personal Details', {
            'fields': ('address', 'date_of_birth', 'emergency_contact', 'profile_picture'),
        }),
        ('Audit Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )


@admin.register(Employee)
class EmployeeAdmin(admin.ModelAdmin):
    """Django Admin configuration for Employee."""

    list_display = (
        'id',
        'employee_id',
        'full_name',
        'email',
        'department',
        'job_title',
        'employment_status',
        'date_of_joining',
        'salary',
    )
    list_filter = ('employment_status', 'department', 'job_title', 'date_of_joining')
    search_fields = ('employee_id', 'first_name', 'last_name', 'email', 'phone_number', 'job_title')
    ordering = ('employee_id', 'last_name', 'first_name')
    list_select_related = ('department', 'user')
    readonly_fields = ('created_at', 'updated_at')
    inlines = [EmployeeProfileInline]
    fieldsets = (
        ('Identity & Account', {
            'fields': ('employee_id', 'user', 'first_name', 'last_name', 'email', 'phone_number'),
        }),
        ('Job & Department', {
            'fields': ('department', 'job_title', 'date_of_joining', 'salary', 'employment_status'),
        }),
        ('Audit Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )


@admin.register(EmployeeProfile)
class EmployeeProfileAdmin(admin.ModelAdmin):
    """Django Admin configuration for EmployeeProfile."""

    list_display = ('id', 'employee', 'date_of_birth', 'emergency_contact', 'created_at', 'updated_at')
    list_filter = ('date_of_birth', 'employee__department', 'employee__employment_status')
    search_fields = (
        'employee__employee_id',
        'employee__first_name',
        'employee__last_name',
        'employee__email',
        'address',
        'emergency_contact',
    )
    ordering = ('employee__employee_id',)
    list_select_related = ('employee', 'employee__department')
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Employee Reference', {
            'fields': ('employee',),
        }),
        ('Personal Information', {
            'fields': ('date_of_birth', 'address', 'emergency_contact', 'profile_picture'),
        }),
        ('Audit Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )
