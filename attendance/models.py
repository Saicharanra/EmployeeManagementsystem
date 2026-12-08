from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Attendance(models.Model):
    """Daily attendance entry for an employee with working hours calculation."""

    class Status(models.TextChoices):
        PRESENT = 'Present', 'Present'
        ABSENT = 'Absent', 'Absent'
        HALF_DAY = 'Half Day', 'Half Day'
        ON_LEAVE = 'On Leave', 'On Leave'

    employee = models.ForeignKey(
        'employees.Employee',
        on_delete=models.CASCADE,
        related_name='attendance_records',
    )
    attendance_date = models.DateField(db_index=True)
    check_in = models.TimeField(null=True, blank=True)
    check_out = models.TimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PRESENT,
        db_index=True,
    )
    total_working_hours = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    remarks = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-attendance_date', 'employee__last_name', 'employee__first_name']
        constraints = [
            models.UniqueConstraint(
                fields=['employee', 'attendance_date'],
                name='unique_employee_attendance_per_date',
            ),
        ]
        indexes = [
            models.Index(fields=['employee', 'attendance_date']),
            models.Index(fields=['attendance_date', 'status']),
        ]

    def calculate_working_hours(self):
        """Calculate total working hours between check_in and check_out safely."""
        if self.check_in and self.check_out and self.attendance_date:
            start_dt = datetime.combine(self.attendance_date, self.check_in)
            end_dt = datetime.combine(self.attendance_date, self.check_out)
            if end_dt > start_dt:
                hours = Decimal((end_dt - start_dt).total_seconds()) / Decimal('3600')
                return hours.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        return Decimal('0.00')

    def clean(self):
        super().clean()
        if self.check_in and self.check_out and self.check_out <= self.check_in:
            raise ValidationError(
                {'check_out': 'Check-out time must be later than check-in time.'}
            )
        if self.check_out and not self.check_in:
            raise ValidationError(
                {'check_out': 'Check-in time is required before recording check-out.'}
            )

    def save(self, *args, **kwargs):
        self.total_working_hours = self.calculate_working_hours()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.employee.full_name} - {self.attendance_date} ({self.status})'
