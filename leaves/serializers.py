from rest_framework import serializers

from employees.models import Employee
from .models import Leave


class LeaveSerializer(serializers.ModelSerializer):
    """Serializer for submitting, listing, and reviewing Leave applications."""

    employee_code = serializers.CharField(source='employee.employee_id', read_only=True)
    employee_name = serializers.CharField(source='employee.full_name', read_only=True)
    reviewed_by_username = serializers.CharField(source='reviewed_by.username', read_only=True, default=None)
    duration_days = serializers.IntegerField(read_only=True)
    employee = serializers.PrimaryKeyRelatedField(
        queryset=Employee.objects.all(),
        required=False,
    )

    class Meta:
        model = Leave
        fields = (
            'id',
            'employee',
            'employee_code',
            'employee_name',
            'leave_type',
            'start_date',
            'end_date',
            'duration_days',
            'reason',
            'status',
            'reviewed_by',
            'reviewed_by_username',
            'review_comment',
            'applied_at',
            'reviewed_at',
            'updated_at',
        )
        read_only_fields = (
            'id',
            'employee_code',
            'employee_name',
            'duration_days',
            'reviewed_by',
            'reviewed_by_username',
            'applied_at',
            'reviewed_at',
            'updated_at',
        )

    def validate(self, attrs):
        request = self.context.get('request')
        employee = attrs.get('employee')

        if employee is None:
            if self.instance is not None:
                employee = self.instance.employee
            elif request and getattr(request.user, 'employee_profile', None):
                employee = request.user.employee_profile
                attrs['employee'] = employee
            else:
                raise serializers.ValidationError(
                    {'employee': 'Employee is required or user must have a linked employee profile.'}
                )

        if self.instance is None:
            requested_status = attrs.get('status')
            if requested_status and requested_status != Leave.Status.PENDING:
                raise serializers.ValidationError(
                    {'status': 'New leave applications must start in Pending status.'}
                )
            attrs['status'] = Leave.Status.PENDING
        else:
            if self.instance.status != Leave.Status.PENDING:
                raise serializers.ValidationError(
                    {'status': f'Cannot modify a leave application that is already {self.instance.status}.'}
                )
            if 'status' in attrs and attrs['status'] not in (
                Leave.Status.PENDING,
                Leave.Status.APPROVED,
                Leave.Status.REJECTED,
            ):
                raise serializers.ValidationError(
                    {'status': 'Review status must be Approved or Rejected.'}
                )

        start_date = attrs.get('start_date', getattr(self.instance, 'start_date', None))
        end_date = attrs.get('end_date', getattr(self.instance, 'end_date', None))

        if start_date and end_date and start_date > end_date:
            raise serializers.ValidationError(
                {'end_date': 'End date must be on or after start date.'}
            )

        target_status = attrs.get('status', getattr(self.instance, 'status', Leave.Status.PENDING))
        if (
            employee
            and start_date
            and end_date
            and start_date <= end_date
            and target_status in (Leave.Status.PENDING, Leave.Status.APPROVED)
        ):
            overlapping = Leave.objects.filter(
                employee=employee,
                status__in=[Leave.Status.PENDING, Leave.Status.APPROVED],
                start_date__lte=end_date,
                end_date__gte=start_date,
            )
            if self.instance:
                overlapping = overlapping.exclude(pk=self.instance.pk)
            if overlapping.exists():
                raise serializers.ValidationError(
                    {
                        'non_field_errors': [
                            'Leave dates overlap with an existing Pending or Approved leave application.'
                        ]
                    }
                )

        return attrs


class LeaveReviewActionSerializer(serializers.Serializer):
    """Input payload for approve/reject convenience actions."""

    review_comment = serializers.CharField(required=False, allow_blank=True, default='')


class LeaveSummarySerializer(serializers.Serializer):
    """Schema serializer for authorized leave summary reports."""

    total_applications = serializers.IntegerField()
    pending = serializers.IntegerField()
    approved = serializers.IntegerField()
    rejected = serializers.IntegerField()
    cancelled = serializers.IntegerField()
    casual = serializers.IntegerField()
    sick = serializers.IntegerField()
    earned = serializers.IntegerField()
    unpaid = serializers.IntegerField()
    total_approved_days = serializers.IntegerField()
