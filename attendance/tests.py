from datetime import date, time
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.test import APITestCase

from departments.models import Department
from employees.models import Employee
from .models import Attendance

User = get_user_model()


class AttendanceAPITests(APITestCase):
    """Phase 6 tests for check-in/check-out, working hours, CRUD, reports, constraints, and RBAC."""

    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        hr_group, _ = Group.objects.get_or_create(name='HR')
        emp_group, _ = Group.objects.get_or_create(name='Employee')

        self.admin = User.objects.create_superuser('att_admin', 'aadmin@example.com', 'AdminPass123!')
        self.admin.groups.add(admin_group)

        self.hr_user = User.objects.create_user('att_hr', 'ahr@example.com', 'HrPass123!')
        self.hr_user.groups.add(hr_group)

        self.emp_user_1 = User.objects.create_user('att_emp1', 'aemp1@example.com', 'EmpPass123!')
        self.emp_user_1.groups.add(emp_group)

        self.emp_user_2 = User.objects.create_user('att_emp2', 'aemp2@example.com', 'EmpPass123!')
        self.emp_user_2.groups.add(emp_group)

        self.dept = Department.objects.create(name='Operations')

        self.emp1 = Employee.objects.create(
            user=self.emp_user_1,
            employee_id='EMP301',
            first_name='Liam',
            last_name='Kerr',
            email='aemp1@example.com',
            phone_number='+15550300001',
            job_title='Operator',
            department=self.dept,
            date_of_joining='2023-06-01',
            salary='62000.00',
        )
        self.emp2 = Employee.objects.create(
            user=self.emp_user_2,
            employee_id='EMP302',
            first_name='Sophia',
            last_name='Ray',
            email='aemp2@example.com',
            phone_number='+15550300002',
            job_title='Coordinator',
            department=self.dept,
            date_of_joining='2023-07-01',
            salary='64000.00',
        )

    def test_check_in_duplicate_prevention_and_check_out_working_hours(self):
        self.client.force_authenticate(user=self.emp_user_1)

        # Cannot check in on behalf of another employee
        spoof_resp = self.client.post(
            '/api/attendance/check-in/',
            {'employee': self.emp2.id, 'attendance_date': '2026-12-10', 'check_in': '09:00:00'},
            format='json',
        )
        self.assertEqual(spoof_resp.status_code, status.HTTP_403_FORBIDDEN)

        # Valid check-in
        in_resp = self.client.post(
            '/api/attendance/check-in/',
            {'attendance_date': '2026-12-10', 'check_in': '09:00:00', 'remarks': 'Morning shift'},
            format='json',
        )
        self.assertEqual(in_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(in_resp.data['employee'], self.emp1.id)
        self.assertEqual(in_resp.data['status'], 'Present')
        self.assertEqual(in_resp.data['total_working_hours'], '0.00')

        # Duplicate check-in on the same date rejected
        dup_in = self.client.post(
            '/api/attendance/check-in/',
            {'attendance_date': '2026-12-10', 'check_in': '09:15:00'},
            format='json',
        )
        self.assertEqual(dup_in.status_code, status.HTTP_400_BAD_REQUEST)

        # Invalid check-out before check-in rejected
        bad_out = self.client.post(
            '/api/attendance/check-out/',
            {'attendance_date': '2026-12-10', 'check_out': '08:30:00'},
            format='json',
        )
        self.assertEqual(bad_out.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid check-out calculates working hours accurately (09:00 to 17:30 -> 8.50 hrs)
        ok_out = self.client.post(
            '/api/attendance/check-out/',
            {'attendance_date': '2026-12-10', 'check_out': '17:30:00'},
            format='json',
        )
        self.assertEqual(ok_out.status_code, status.HTTP_200_OK)
        self.assertEqual(ok_out.data['total_working_hours'], '8.50')

    def test_checkout_without_checkin_rejected(self):
        self.client.force_authenticate(user=self.emp_user_1)
        resp = self.client.post(
            '/api/attendance/check-out/',
            {'attendance_date': '2026-12-11', 'check_out': '17:00:00'},
            format='json',
        )
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicate_attendance_database_constraint_and_hr_crud(self):
        Attendance.objects.create(
            employee=self.emp1,
            attendance_date=date(2026, 12, 1),
            check_in=time(9, 0),
            check_out=time(17, 0),
            status=Attendance.Status.PRESENT,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Attendance.objects.create(
                    employee=self.emp1,
                    attendance_date=date(2026, 12, 1),
                    status=Attendance.Status.ABSENT,
                )

        # HR can create, update, filter, and delete attendance
        self.client.force_authenticate(user=self.hr_user)
        hr_create = self.client.post(
            '/api/attendance/',
            {
                'employee': self.emp2.id,
                'attendance_date': '2026-12-01',
                'check_in': '09:00:00',
                'check_out': '13:30:00',
                'status': 'Half Day',
            },
            format='json',
        )
        self.assertEqual(hr_create.status_code, status.HTTP_201_CREATED)
        self.assertEqual(hr_create.data['total_working_hours'], '4.50')
        att_id = hr_create.data['id']

        # HR duplicate API create rejected
        hr_dup = self.client.post(
            '/api/attendance/',
            {'employee': self.emp2.id, 'attendance_date': '2026-12-01', 'status': 'Absent'},
            format='json',
        )
        self.assertEqual(hr_dup.status_code, status.HTTP_400_BAD_REQUEST)

        # HR PATCH updates and recalculates working hours
        hr_patch = self.client.patch(
            f'/api/attendance/{att_id}/',
            {'check_out': '18:00:00', 'status': 'Present'},
            format='json',
        )
        self.assertEqual(hr_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(hr_patch.data['total_working_hours'], '9.00')

        # HR sees all records and can filter
        list_resp = self.client.get(f'/api/attendance/?employee={self.emp1.id}&status=Present')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 1)

        self.assertEqual(self.client.delete(f'/api/attendance/{att_id}/').status_code, status.HTTP_204_NO_CONTENT)

    def test_attendance_reports_and_employee_isolation(self):
        Attendance.objects.create(
            employee=self.emp1,
            attendance_date=date(2026, 12, 1),
            check_in=time(9, 0),
            check_out=time(17, 0),
            status=Attendance.Status.PRESENT,
        )
        Attendance.objects.create(
            employee=self.emp1,
            attendance_date=date(2026, 12, 2),
            check_in=time(9, 0),
            check_out=time(13, 0),
            status=Attendance.Status.HALF_DAY,
        )
        Attendance.objects.create(
            employee=self.emp1,
            attendance_date=date(2026, 12, 3),
            status=Attendance.Status.ON_LEAVE,
        )
        att2 = Attendance.objects.create(
            employee=self.emp2,
            attendance_date=date(2026, 12, 1),
            status=Attendance.Status.ABSENT,
        )

        # Employee my-summary and data isolation
        self.client.force_authenticate(user=self.emp_user_1)

        list_own = self.client.get('/api/attendance/')
        self.assertEqual(list_own.status_code, status.HTTP_200_OK)
        self.assertEqual(list_own.data['count'], 3)

        my_summary = self.client.get('/api/attendance/my-summary/?year=2026&month=12')
        self.assertEqual(my_summary.status_code, status.HTTP_200_OK)
        self.assertEqual(my_summary.data['total_working_days'], 3)
        self.assertEqual(my_summary.data['present_days'], 1)
        self.assertEqual(my_summary.data['half_days'], 1)
        self.assertEqual(my_summary.data['leave_days'], 1)
        self.assertEqual(my_summary.data['absent_days'], 0)
        self.assertEqual(Decimal(str(my_summary.data['total_working_hours'])), Decimal('12.00'))

        # Employee cannot access another employee's record, summary, monthly-report, or HR write endpoints
        self.assertEqual(self.client.get(f'/api/attendance/{att2.id}/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f'/api/attendance/employee/{self.emp2.id}/summary/?year=2026&month=12').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.get('/api/attendance/monthly-report/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post('/api/attendance/', {'employee': self.emp1.id, 'attendance_date': '2026-12-08'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.patch(f'/api/attendance/{att2.id}/', {'status': 'Present'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.delete(f'/api/attendance/{att2.id}/').status_code, status.HTTP_403_FORBIDDEN)

        # HR can access monthly-report and any employee summary
        self.client.force_authenticate(user=self.hr_user)
        report = self.client.get('/api/attendance/monthly-report/?year=2026&month=12')
        self.assertEqual(report.status_code, status.HTTP_200_OK)
        self.assertEqual(report.data['count'], 2)

        emp2_summary = self.client.get(f'/api/attendance/employee/{self.emp2.id}/summary/?year=2026&month=12')
        self.assertEqual(emp2_summary.status_code, status.HTTP_200_OK)
        self.assertEqual(emp2_summary.data['absent_days'], 1)
