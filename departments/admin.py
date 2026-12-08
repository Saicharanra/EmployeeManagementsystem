from django.contrib import admin
from django.db.models import Count

from .models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    """Django Admin configuration for Department."""

    list_display = ('id', 'name', 'employee_count', 'created_at', 'updated_at')
    list_filter = ('created_at', 'updated_at')
    search_fields = ('name', 'description')
    ordering = ('name',)
    readonly_fields = ('created_at', 'updated_at')
    fieldsets = (
        ('Department Information', {
            'fields': ('name', 'description'),
        }),
        ('Audit Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_employee_count=Count('employees'))

    @admin.display(description='Employees', ordering='_employee_count')
    def employee_count(self, obj):
        return obj._employee_count
