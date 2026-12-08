from datetime import date, time, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand
from django.db import transaction

from django.utils import timezone

from attendance.models import Attendance
from departments.models import Department
from employees.models import Employee, EmployeeProfile
from employees.permissions import ROLE_GROUPS
from leaves.models import Leave

User = get_user_model()


class Command(BaseCommand):
    """Populate the database with synthetic sample departments, employees, profiles, attendance, and leaves."""

    help = 'Seed the database with 4 departments, 10 employees, profiles, attendance records, and leave requests.'

    @transaction.atomic
    def handle(self, *args, **options):
        groups = {name: Group.objects.get_or_create(name=name)[0] for name in ROLE_GROUPS}

        admin_user, created = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@example.com',
                'first_name': 'System',
                'last_name': 'Administrator',
                'is_staff': True,
                'is_superuser': True,
            },
        )
        if created:
            admin_user.set_password('AdminPass123!')
            admin_user.save()
        admin_user.groups.add(groups['Admin'])

        departments_data = [
            ('Engineering', 'Software architecture, backend services, and quality assurance.'),
            ('Human Resources', 'Talent acquisition, onboarding, and employee relations.'),
            ('Finance', 'Financial planning, payroll, and accounting operations.'),
            ('Operations', 'Infrastructure, facilities, and service delivery.'),
        ]
        departments = {}
        for name, desc in departments_data:
            dept, _ = Department.objects.get_or_create(name=name, defaults={'description': desc})
            departments[name] = dept

        employees_data = [
            ('EMP001', 'emp1', 'Aarav', 'Sharma', 'aarav.sharma@example.com', '+1-555-0101', date(1992, 3, 14), '101 Sample Way', '+1-555-9101', 'Backend Engineer', 'Engineering', date(2022, 4, 1), Decimal('98000.00')),
            ('EMP002', 'emp2', 'Elena', 'Rostova', 'elena.rostova@example.com', '+1-555-0102', date(1990, 7, 22), '102 Sample Way', '+1-555-9102', 'Engineering Lead', 'Engineering', date(2021, 1, 15), Decimal('125000.00')),
            ('EMP003', 'emp3', 'Marcus', 'Vance', 'marcus.vance@example.com', '+1-555-0103', date(1994, 11, 5), '103 Sample Way', '+1-555-9103', 'QA Engineer', 'Engineering', date(2023, 6, 10), Decimal('82000.00')),
            ('EMP004', 'emp4', 'Priya', 'Nair', 'priya.nair@example.com', '+1-555-0104', date(1993, 9, 18), '104 Sample Way', '+1-555-9104', 'DevOps Specialist', 'Engineering', date(2023, 2, 20), Decimal('102000.00')),
            ('EMP005', 'emp5', 'Hannah', 'Cole', 'hannah.cole@example.com', '+1-555-0105', date(1989, 1, 30), '105 Sample Way', '+1-555-9105', 'HR Manager', 'Human Resources', date(2020, 8, 3), Decimal('91000.00')),
            ('EMP006', 'emp6', 'David', 'Kim', 'david.kim@example.com', '+1-555-0106', date(1995, 5, 12), '106 Sample Way', '+1-555-9106', 'Talent Specialist', 'Human Resources', date(2024, 3, 11), Decimal('68000.00')),
            ('EMP007', 'emp7', 'Sofia', 'Mendez', 'sofia.mendez@example.com', '+1-555-0107', date(1991, 12, 8), '107 Sample Way', '+1-555-9107', 'Senior Accountant', 'Finance', date(2022, 9, 1), Decimal('89000.00')),
            ('EMP008', 'emp8', 'Lucas', 'Grant', 'lucas.grant@example.com', '+1-555-0108', date(1993, 4, 25), '108 Sample Way', '+1-555-9108', 'Financial Analyst', 'Finance', date(2024, 1, 8), Decimal('76000.00')),
            ('EMP009', 'emp9', 'Maya', 'Brooks', 'maya.brooks@example.com', '+1-555-0109', date(1990, 10, 19), '109 Sample Way', '+1-555-9109', 'Operations Lead', 'Operations', date(2021, 5, 17), Decimal('94000.00')),
            ('EMP010', 'emp10', 'Noah', 'Foster', 'noah.foster@example.com', '+1-555-0110', date(1996, 6, 2), '110 Sample Way', '+1-555-9110', 'Operations Coordinator', 'Operations', date(2024, 7, 15), Decimal('64000.00')),
        ]

        employees = []
        for (
            emp_code,
            username,
            first_name,
            last_name,
            email,
            phone,
            dob,
            address,
            emergency_contact,
            job_title,
            dept_name,
            date_of_joining,
            salary,
        ) in employees_data:
            user, user_created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': email,
                    'first_name': first_name,
                    'last_name': last_name,
                    'is_staff': False,
                },
            )
            if user_created:
                user.set_password('EmployeePass123!')
                user.save()
            target_group = groups['HR'] if username == 'emp5' else groups['Employee']
            user.groups.add(target_group)

            emp, _ = Employee.objects.get_or_create(
                employee_id=emp_code,
                defaults={
                    'user': user,
                    'first_name': first_name,
                    'last_name': last_name,
                    'email': email,
                    'phone_number': phone,
                    'job_title': job_title,
                    'department': departments[dept_name],
                    'date_of_joining': date_of_joining,
                    'salary': salary,
                    'employment_status': Employee.EmploymentStatus.ACTIVE,
                },
            )
            EmployeeProfile.objects.get_or_create(
                employee=emp,
                defaults={
                    'address': address,
                    'date_of_birth': dob,
                    'emergency_contact': emergency_contact,
                },
            )
            employees.append(emp)

        # Create 5 days of attendance entries for each employee
        base_date = date(2026, 12, 1)
        status_cycle = [
            Attendance.Status.PRESENT,
            Attendance.Status.PRESENT,
            Attendance.Status.HALF_DAY,
            Attendance.Status.PRESENT,
            Attendance.Status.ABSENT,
        ]
        attendance_count = 0
        for idx, emp in enumerate(employees):
            for day_offset in range(5):
                att_date = base_date + timedelta(days=day_offset)
                att_status = status_cycle[(idx + day_offset) % len(status_cycle)]
                check_in = time(9, 0) if att_status in (Attendance.Status.PRESENT, Attendance.Status.HALF_DAY) else None
                check_out = (
                    time(17, 30)
                    if att_status == Attendance.Status.PRESENT
                    else (time(13, 30) if att_status == Attendance.Status.HALF_DAY else None)
                )
                _, att_created = Attendance.objects.get_or_create(
                    employee=emp,
                    attendance_date=att_date,
                    defaults={
                        'check_in': check_in,
                        'check_out': check_out,
                        'status': att_status,
                        'remarks': 'Sample seeded attendance record',
                    },
                )
                if att_created:
                    attendance_count += 1

        # Create sample leave requests
        now = timezone.now()
        leaves_data = [
            (employees[0], Leave.LeaveType.CASUAL, date(2026, 12, 14), date(2026, 12, 16), 'Family event', Leave.Status.APPROVED, admin_user, 'Approved for 3 days', now),
            (employees[1], Leave.LeaveType.SICK, date(2026, 12, 18), date(2026, 12, 19), 'Flu recovery', Leave.Status.PENDING, None, '', None),
            (employees[2], Leave.LeaveType.UNPAID, date(2026, 12, 21), date(2026, 12, 23), 'Extended personal travel', Leave.Status.REJECTED, admin_user, 'Peak release window', now),
            (employees[4], Leave.LeaveType.EARNED, date(2026, 12, 28), date(2026, 12, 30), 'Year-end break', Leave.Status.PENDING, None, '', None),
        ]
        leave_count = 0
        for emp, ltype, start, end, reason, lstatus, reviewer, comment, rev_at in leaves_data:
            _, l_created = Leave.objects.get_or_create(
                employee=emp,
                start_date=start,
                end_date=end,
                defaults={
                    'leave_type': ltype,
                    'reason': reason,
                    'status': lstatus,
                    'reviewed_by': reviewer,
                    'review_comment': comment,
                    'reviewed_at': rev_at,
                },
            )
            if l_created:
                leave_count += 1

        self.stdout.write(
            self.style.SUCCESS(
                f'Seed complete: {Department.objects.count()} departments, '
                f'{Employee.objects.count()} employees, '
                f'{EmployeeProfile.objects.count()} profiles, '
                f'{Attendance.objects.count()} attendance records (+{attendance_count} new), '
                f'{Leave.objects.count()} leave requests (+{leave_count} new).'
            )
        )
