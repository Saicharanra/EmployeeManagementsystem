from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone


phone_validator = RegexValidator(
    regex=r'^\+?[0-9\s\-()]{7,20}$',
    message='Enter a valid phone number (7 to 20 digits, optional +, spaces, hyphens, or parentheses).',
)


class Employee(models.Model):
    """Represents an employee record linked to a department and optional auth user."""

    class EmploymentStatus(models.TextChoices):
        ACTIVE = 'Active', 'Active'
        INACTIVE = 'Inactive', 'Inactive'
        ON_LEAVE = 'On Leave', 'On Leave'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='employee_profile',
    )
    employee_id = models.CharField(
        max_length=20,
        unique=True,
        db_index=True,
        help_text='Unique company employee identifier (e.g., EMP001).',
    )
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField(unique=True, db_index=True)
    phone_number = models.CharField(max_length=20, validators=[phone_validator])
    job_title = models.CharField(max_length=120, db_index=True)
    date_of_joining = models.DateField()
    salary = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    employment_status = models.CharField(
        max_length=20,
        choices=EmploymentStatus.choices,
        default=EmploymentStatus.ACTIVE,
        db_index=True,
    )
    department = models.ForeignKey(
        'departments.Department',
        on_delete=models.PROTECT,
        related_name='employees',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['employee_id', 'last_name', 'first_name']
        indexes = [
            models.Index(fields=['employee_id']),
            models.Index(fields=['email']),
            models.Index(fields=['department', 'job_title']),
            models.Index(fields=['employment_status']),
            models.Index(fields=['last_name', 'first_name']),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(salary__gte=0),
                name='employee_salary_non_negative',
            ),
        ]

    @property
    def full_name(self):
        return f'{self.first_name} {self.last_name}'.strip()

    def clean(self):
        super().clean()
        errors = {}

        if self.employee_id is not None:
            normalized_emp_id = self.employee_id.strip().upper()
            if not normalized_emp_id:
                errors['employee_id'] = 'Employee ID cannot be blank.'
            else:
                qs = Employee.objects.filter(employee_id__iexact=normalized_emp_id)
                if self.pk:
                    qs = qs.exclude(pk=self.pk)
                if qs.exists():
                    errors['employee_id'] = 'An employee with this Employee ID already exists.'
                self.employee_id = normalized_emp_id

        if self.email:
            normalized_email = self.email.strip().lower()
            qs = Employee.objects.filter(email__iexact=normalized_email)
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                errors['email'] = 'An employee with this email already exists.'
            self.email = normalized_email

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.employee_id:
            self.employee_id = self.employee_id.strip().upper()
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.employee_id} - {self.full_name} ({self.job_title})'


class EmployeeProfile(models.Model):
    """Stores personal profile information linked one-to-one with an Employee."""

    employee = models.OneToOneField(
        Employee,
        on_delete=models.CASCADE,
        related_name='profile',
    )
    address = models.TextField()
    date_of_birth = models.DateField()
    emergency_contact = models.CharField(max_length=120)
    profile_picture = models.ImageField(
        upload_to='profile_pictures/',
        blank=True,
        null=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['employee__employee_id']
        indexes = [
            models.Index(fields=['date_of_birth']),
        ]

    def clean(self):
        super().clean()
        errors = {}
        today = timezone.localdate()

        if self.date_of_birth and self.date_of_birth >= today:
            errors['date_of_birth'] = 'Date of birth must be in the past.'

        if self.employee_id and self.date_of_birth:
            if self.employee.date_of_joining and self.employee.date_of_joining < self.date_of_birth:
                errors['date_of_birth'] = 'Date of birth cannot be later than date of joining.'

        if self.address is not None and not self.address.strip():
            errors['address'] = 'Address cannot be blank.'

        if self.emergency_contact is not None and not self.emergency_contact.strip():
            errors['emergency_contact'] = 'Emergency contact cannot be blank.'

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        return f'Profile of {self.employee.full_name} ({self.employee.employee_id})'
