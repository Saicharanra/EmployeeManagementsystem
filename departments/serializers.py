from rest_framework import serializers

from employees.models import Employee
from employees.serializers import EmployeePublicSummarySerializer
from .models import Department


class DepartmentSerializer(serializers.ModelSerializer):
    """Serializer for listing, creating, and updating departments."""

    employee_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = ('id', 'name', 'description', 'employee_count', 'created_at', 'updated_at')
        read_only_fields = ('id', 'employee_count', 'created_at', 'updated_at')

    def get_employee_count(self, obj) -> int:
        annotated = getattr(obj, 'employee_count', None)
        if annotated is not None:
            return annotated
        return obj.employees.count()

    def validate_name(self, value):
        normalized = value.strip()
        if not normalized:
            raise serializers.ValidationError('Department name cannot be blank.')
        qs = Department.objects.filter(name__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A department with this name already exists.')
        return normalized


class DepartmentDetailSerializer(DepartmentSerializer):
    """Department serializer that also displays employees belonging to the department."""

    employees = EmployeePublicSummarySerializer(many=True, read_only=True)

    class Meta(DepartmentSerializer.Meta):
        fields = ('id', 'name', 'description', 'employee_count', 'employees', 'created_at', 'updated_at')


class DepartmentEmployeeSerializer(serializers.ModelSerializer):
    """Serializer for listing employees assigned to a specific department."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Employee
        fields = (
            'id',
            'employee_id',
            'full_name',
            'email',
            'job_title',
            'employment_status',
        )


class DepartmentStatisticsSerializer(serializers.Serializer):
    """Schema serializer for department headcount statistics."""

    id = serializers.IntegerField()
    department_name = serializers.CharField()
    total_employees = serializers.IntegerField()
    active_employees = serializers.IntegerField()
    inactive_employees = serializers.IntegerField()
    on_leave_employees = serializers.IntegerField()


class AssignEmployeeSerializer(serializers.Serializer):
    """Validates employee assignment to a department."""

    employee_id = serializers.PrimaryKeyRelatedField(queryset=Employee.objects.all(), source='employee')
