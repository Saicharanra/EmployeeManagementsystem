from rest_framework import serializers

from attendance.models import Attendance
from employees.models import Employee
from leaves.models import Leave


class EmployeeDirectoryReportSerializer(serializers.ModelSerializer):
    """Non-sensitive employee directory report representation (no salaries or credentials)."""

    full_name = serializers.CharField(read_only=True)
    department_id = serializers.IntegerField(source='department.id', read_only=True)
    department_name = serializers.CharField(source='department.name', read_only=True)

    class Meta:
        model = Employee
        fields = (
            'id',
            'employee_id',
            'full_name',
            'email',
            'phone_number',
            'job_title',
            'department_id',
            'department_name',
            'date_of_joining',
            'employment_status',
        )


class DepartmentReportSerializer(serializers.Serializer):
    """Department-wise employee headcount breakdown."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField()
    total_employees = serializers.IntegerField()
    active_employees = serializers.IntegerField()
    inactive_employees = serializers.IntegerField()
    on_leave_employees = serializers.IntegerField()
    created_at = serializers.DateTimeField()


class AttendanceReportSerializer(serializers.ModelSerializer):
    """Attendance report record serializer with department and employee metadata."""

    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    department_name = serializers.CharField(source='employee.department.name', read_only=True)
    employment_status = serializers.CharField(source='employee.employment_status', read_only=True)

    class Meta:
        model = Attendance
        fields = (
            'id',
            'employee_id',
            'employee_code',
            'employee_name',
            'department_name',
            'employment_status',
            'attendance_date',
            'check_in',
            'check_out',
            'status',
            'total_working_hours',
            'remarks',
        )


class MonthlyAttendanceReportRowSerializer(serializers.Serializer):
    """Monthly aggregated attendance report row."""

    employee_id = serializers.IntegerField()
    employee_code = serializers.CharField()
    employee_name = serializers.CharField()
    department_name = serializers.CharField()
    year = serializers.IntegerField()
    month = serializers.IntegerField()
    total_working_days = serializers.IntegerField()
    present_days = serializers.IntegerField()
    absent_days = serializers.IntegerField()
    half_days = serializers.IntegerField()
    leave_days = serializers.IntegerField()
    total_working_hours = serializers.DecimalField(max_digits=7, decimal_places=2)


class LeaveReportSerializer(serializers.ModelSerializer):
    """Leave application report serializer."""

    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    department_name = serializers.CharField(source='employee.department.name', read_only=True)
    employment_status = serializers.CharField(source='employee.employment_status', read_only=True)
    duration_days = serializers.IntegerField(read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True, default=None)

    class Meta:
        model = Leave
        fields = (
            'id',
            'employee_id',
            'employee_code',
            'employee_name',
            'department_name',
            'employment_status',
            'leave_type',
            'start_date',
            'end_date',
            'duration_days',
            'status',
            'reason',
            'reviewed_by_username',
            'review_comment',
            'applied_at',
            'reviewed_at',
        )
