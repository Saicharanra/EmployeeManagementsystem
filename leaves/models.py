from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Leave(models.Model):
    """Leave application submitted by an employee and reviewed by HR or Admin."""

    class LeaveType(models.TextChoices):
        CASUAL = 'Casual', 'Casual'
        SICK = 'Sick', 'Sick'
        EARNED = 'Earned', 'Earned'
        UNPAID = 'Unpaid', 'Unpaid'

    class Status(models.TextChoices):
        PENDING = 'Pending', 'Pending'
        APPROVED = 'Approved', 'Approved'
        REJECTED = 'Rejected', 'Rejected'
        CANCELLED = 'Cancelled', 'Cancelled'

    employee = models.ForeignKey(
        'employees.Employee',
        on_delete=models.CASCADE,
        related_name='leave_requests',
    )
    leave_type = models.CharField(max_length=20, choices=LeaveType.choices)
    start_date = models.DateField(db_index=True)
    end_date = models.DateField(db_index=True)
    reason = models.TextField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
        db_index=True,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_leave_requests',
    )
    review_comment = models.TextField(blank=True, default='')
    applied_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-applied_at']
        indexes = [
            models.Index(fields=['employee', 'status']),
            models.Index(fields=['start_date', 'end_date']),
        ]

    @property
    def duration_days(self):
        if self.start_date and self.end_date:
            return (self.end_date - self.start_date).days + 1
        return 0

    def clean(self):
        super().clean()
        errors = {}

        if self.start_date and self.end_date and self.start_date > self.end_date:
            errors['end_date'] = 'End date must be on or after start date.'

        if (
            self.employee_id
            and self.start_date
            and self.end_date
            and self.start_date <= self.end_date
            and self.status in (self.Status.PENDING, self.Status.APPROVED)
        ):
            overlapping = Leave.objects.filter(
                employee_id=self.employee_id,
                status__in=[self.Status.PENDING, self.Status.APPROVED],
                start_date__lte=self.end_date,
                end_date__gte=self.start_date,
            )
            if self.pk:
                overlapping = overlapping.exclude(pk=self.pk)
            if overlapping.exists():
                errors['non_field_errors'] = (
                    'This leave application overlaps with an existing Pending or Approved leave.'
                )

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return (
            f'{self.employee.full_name} - {self.leave_type} '
            f'({self.start_date} to {self.end_date}) [{self.status}]'
        )


# Backward-compatible alias
LeaveRequest = Leave
