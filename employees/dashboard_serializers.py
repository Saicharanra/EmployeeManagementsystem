from rest_framework import serializers


class AdminDashboardSerializer(serializers.Serializer):
    """OpenAPI schema representation for the Admin Dashboard response."""

    total_employees = serializers.IntegerField()
    active_employees = serializers.IntegerField()
    inactive_employees = serializers.IntegerField()
    on_leave_employees = serializers.IntegerField()
    total_departments = serializers.IntegerField()
    today_attendance_summary = serializers.DictField()
    pending_leave_count = serializers.IntegerField()
    pending_leave_applications = serializers.ListField(child=serializers.DictField())
    department_employee_counts = serializers.ListField(child=serializers.DictField())
    recent_employee_registrations = serializers.ListField(child=serializers.DictField())
    monthly_attendance_trends = serializers.ListField(child=serializers.DictField())


class HRDashboardSerializer(serializers.Serializer):
    """OpenAPI schema representation for the HR Dashboard response."""

    employee_overview = serializers.DictField()
    department_employee_counts = serializers.ListField(child=serializers.DictField())
    today_attendance = serializers.DictField()
    pending_leave_count = serializers.IntegerField()
    pending_leave_approvals = serializers.ListField(child=serializers.DictField())
    recent_leave_applications = serializers.ListField(child=serializers.DictField())
    monthly_attendance_summaries = serializers.ListField(child=serializers.DictField())


class EmployeeDashboardSerializer(serializers.Serializer):
    """OpenAPI schema representation for the Employee Dashboard response."""

    own_profile_summary = serializers.DictField(allow_null=True)
    today_attendance = serializers.DictField(allow_null=True)
    monthly_attendance_summary = serializers.DictField()
    leave_balance = serializers.DictField(allow_null=True)
    leave_balance_note = serializers.CharField()
    leave_summary = serializers.DictField()
    recent_leave_applications = serializers.ListField(child=serializers.DictField())
