from rest_framework import serializers

from employees.models import Employee
from .models import Attendance


class AttendanceSerializer(serializers.ModelSerializer):
    """Serializer for HR/Admin Attendance management with duplicate-date and time validation."""

    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    employee_email = serializers.EmailField(source='employee.email', read_only=True)
    employee = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all())

    class Meta:
        model = Attendance
        fields = (
            'id',
            'employee',
            'employee_code',
            'employee_name',
            'employee_email',
            'attendance_date',
            'check_in',
            'check_out',
            'status',
            'total_working_hours',
            'remarks',
            'created_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'employee_code',
            'employee_name',
            'employee_email',
            'total_working_hours',
            'created_at',
            'updated_at',
        )
        validators = []

    def validate(self, attrs):
        employee = attrs.get('employee', getattr(self.instance, 'employee', None))
        attendance_date = attrs.get('attendance_date', getattr(self.instance, 'attendance_date', None))

        if employee and attendance_date:
            qs = Attendance.objects.filter(employee=employee, attendance_date=attendance_date)
            if self.instance:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise serializers.ValidationError(
                    {'non_field_errors': ['Attendance for this employee on this date already exists.']}
                )

        check_in = attrs.get('check_in', getattr(self.instance, 'check_in', None))
        check_out = attrs.get('check_out', getattr(self.instance, 'check_out', None))

        if check_out and not check_in:
            raise serializers.ValidationError(
                {'check_out': 'Check-in time is required before recording check-out.'}
            )
        if check_in and check_out and check_out <= check_in:
            raise serializers.ValidationError(
                {'check_out': 'Check-out time must be later than check-in time.'}
            )

        return attrs


class CheckInSerializer(serializers.Serializer):
    """Input serializer for employee daily check-in."""

    attendance_date = serializers.DateField(required=False)
    check_in = serializers.TimeField(required=False)
    remarks = serializers.CharField(required=False, allow_blank=True, default='')


class CheckOutSerializer(serializers.Serializer):
    """Input serializer for employee daily check-out."""

    attendance_date = serializers.DateField(required=False)
    check_out = serializers.TimeField(required=False)
    remarks = serializers.CharField(required=False, allow_blank=True)


class AttendanceSummaryItemSerializer(serializers.Serializer):
    """Schema representation for attendance summary reports."""

    employee_id = serializers.IntegerField()
    employee_code = serializers.CharField()
    employee_name = serializers.CharField()
    employee_email = serializers.EmailField()
    year = serializers.IntegerField()
    month = serializers.IntegerField()
    total_working_days = serializers.IntegerField()
    present_days = serializers.IntegerField()
    absent_days = serializers.IntegerField()
    half_days = serializers.IntegerField()
    leave_days = serializers.IntegerField()
    total_working_hours = serializers.DecimalField(max_digits=7, decimal_places=2)
