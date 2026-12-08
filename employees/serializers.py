import re
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from departments.models import Department
from .models import Employee, EmployeeProfile

User = get_user_model()


class DepartmentSerializer(serializers.ModelSerializer):
    """Lightweight Department serializer embedded in Employee API responses."""

    class Meta:
        model = Department
        fields = ('id', 'name')
        read_only_fields = ('id', 'name')


class EmployeeProfileSerializer(serializers.ModelSerializer):
    """Serializer for optional EmployeeProfile personal details."""

    class Meta:
        model = EmployeeProfile
        fields = (
            'id',
            'employee',
            'address',
            'date_of_birth',
            'emergency_contact',
            'profile_picture',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'employee', 'created_at', 'updated_at')

    def validate_date_of_birth(self, value):
        if value >= timezone.localdate():
            raise serializers.ValidationError('Date of birth must be in the past.')
        return value

    def validate_address(self, value):
        if not value.strip():
            raise serializers.ValidationError('Address cannot be blank.')
        return value.strip()

    def validate_emergency_contact(self, value):
        if not value.strip():
            raise serializers.ValidationError('Emergency contact cannot be blank.')
        return value.strip()


class EmployeeSerializer(serializers.ModelSerializer):
    """Serializer for Employee CRUD operations with nested department and optional profile."""

    full_name = serializers.CharField(read_only=True)
    department = serializers.PrimaryKeyRelatedField(
        queryset=Department.objects.all(),
        error_messages={
            'does_not_exist': 'Selected department with id {pk_value} does not exist.',
            'incorrect_type': 'Department must be a valid integer department ID.',
        },
    )
    profile = EmployeeProfileSerializer(required=False, allow_null=True)

    class Meta:
        model = Employee
        fields = (
            'id',
            'employee_id',
            'user',
            'first_name',
            'last_name',
            'full_name',
            'email',
            'phone_number',
            'job_title',
            'salary',
            'department',
            'date_of_joining',
            'employment_status',
            'profile',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'full_name', 'created_at', 'updated_at')

    def validate_employee_id(self, value):
        normalized = value.strip().upper()
        if not normalized:
            raise serializers.ValidationError('Employee ID cannot be blank.')
        if not re.match(r'^[A-Z0-9_-]{2,20}$', normalized):
            raise serializers.ValidationError(
                'Employee ID must be 2 to 20 characters and contain only letters, numbers, hyphens, or underscores.'
            )
        qs = Employee.objects.filter(employee_id__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('An employee with this Employee ID already exists.')
        return normalized

    def validate_email(self, value):
        normalized = value.strip().lower()
        qs = Employee.objects.filter(email__iexact=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('An employee with this email address already exists.')
        return normalized

    def validate_salary(self, value):
        if value is None or value <= Decimal('0.00'):
            raise serializers.ValidationError('Salary must be greater than zero.')
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data['department'] = (
            DepartmentSerializer(instance.department).data if instance.department_id else None
        )
        try:
            profile_obj = instance.profile
        except EmployeeProfile.DoesNotExist:
            profile_obj = None
        data['profile'] = EmployeeProfileSerializer(profile_obj).data if profile_obj else None
        return data

    @transaction.atomic
    def create(self, validated_data):
        profile_data = validated_data.pop('profile', None)
        # Auto-link to an existing unlinked User account with the same email if user not specified.
        if not validated_data.get('user'):
            matching_user = User.objects.filter(
                email__iexact=validated_data['email'],
                employee_profile__isnull=True,
            ).first()
            if matching_user:
                validated_data['user'] = matching_user

        employee = super().create(validated_data)
        if profile_data:
            EmployeeProfile.objects.create(employee=employee, **profile_data)
        return employee

    @transaction.atomic
    def update(self, instance, validated_data):
        profile_data = validated_data.pop('profile', None)
        employee = super().update(instance, validated_data)
        if profile_data:
            EmployeeProfile.objects.update_or_create(
                employee=employee,
                defaults=profile_data,
            )
        return employee


class EmployeePublicSummarySerializer(serializers.ModelSerializer):
    """Non-sensitive employee directory summary used in department listings for non-admins."""

    full_name = serializers.CharField(read_only=True)

    class Meta:
        model = Employee
        fields = ('id', 'employee_id', 'first_name', 'last_name', 'full_name', 'job_title', 'employment_status')
