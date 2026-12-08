import csv
from datetime import date, time
from decimal import Decimal
from io import BytesIO, StringIO

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework import status
from rest_framework.test import APITestCase

from attendance.models import Attendance
from departments.models import Department
from leaves.models import LeaveRequest
from .models import Employee, EmployeeProfile

User = get_user_model()


class EmployeeAndProfileModelTests(APITestCase):
    """Phase 2 tests for Employee, EmployeeProfile, relationships, constraints, and validation."""

    def setUp(self):
        self.dept = Department.objects.create(
            name='Engineering',
            description='Software Engineering Department',
        )

    def test_employee_creation_and_department_relationship(self):
        emp = Employee.objects.create(
            employee_id='EMP001',
            first_name='Alice',
            last_name='Walker',
            email='alice.walker@example.com',
            phone_number='+1-555-0101',
            job_title='Software Engineer',
            date_of_joining=date(2024, 1, 15),
            salary=Decimal('95000.00'),
            employment_status=Employee.EmploymentStatus.ACTIVE,
            department=self.dept,
        )
        self.assertEqual(emp.department, self.dept)
        self.assertIn(emp, self.dept.employees.all())
        self.assertEqual(str(emp), 'EMP001 - Alice Walker (Software Engineer)')

    def test_employee_profile_creation_without_optional_picture(self):
        emp = Employee.objects.create(
            employee_id='EMP002',
            first_name='Bob',
            last_name='Miller',
            email='bob.miller@example.com',
            phone_number='+1-555-0102',
            job_title='QA Analyst',
            date_of_joining=date(2024, 2, 1),
            salary=Decimal('72000.00'),
            department=self.dept,
        )
        profile = EmployeeProfile.objects.create(
            employee=emp,
            address='42 Oak Avenue, Springfield',
            date_of_birth=date(1993, 5, 20),
            emergency_contact='+1-555-9999',
        )
        self.assertEqual(emp.profile, profile)
        self.assertFalse(bool(profile.profile_picture))
        self.assertEqual(str(profile), 'Profile of Bob Miller (EMP002)')

    def test_unique_email_and_employee_id_validation(self):
        Employee.objects.create(
            employee_id='EMP010',
            first_name='Clara',
            last_name='Oswald',
            email='clara@example.com',
            phone_number='+1-555-0110',
            job_title='Developer',
            date_of_joining=date(2024, 3, 1),
            salary=Decimal('85000.00'),
            department=self.dept,
        )

        # Duplicate employee_id fails model validation
        dup_emp_id = Employee(
            employee_id='emp010',
            first_name='Other',
            last_name='User',
            email='other@example.com',
            phone_number='+1-555-0111',
            job_title='Developer',
            date_of_joining=date(2024, 3, 1),
            salary=Decimal('80000.00'),
            department=self.dept,
        )
        with self.assertRaises(ValidationError) as ctx1:
            dup_emp_id.full_clean()
        self.assertIn('employee_id', ctx1.exception.message_dict)

        # Duplicate email fails model validation
        dup_email = Employee(
            employee_id='EMP011',
            first_name='Other',
            last_name='User',
            email='CLARA@example.com',
            phone_number='+1-555-0111',
            job_title='Developer',
            date_of_joining=date(2024, 3, 1),
            salary=Decimal('80000.00'),
            department=self.dept,
        )
        with self.assertRaises(ValidationError) as ctx2:
            dup_email.full_clean()
        self.assertIn('email', ctx2.exception.message_dict)

        # Database unique constraint also blocks duplicate employee_id
        with self.assertRaises(IntegrityError):
            Employee.objects.create(
                employee_id='EMP010',
                first_name='Dup',
                last_name='DB',
                email='unique_db@example.com',
                phone_number='+1-555-0112',
                job_title='Developer',
                date_of_joining=date(2024, 3, 1),
                salary=Decimal('80000.00'),
                department=self.dept,
            )

    def test_required_field_validation(self):
        empty_emp = Employee()
        with self.assertRaises(ValidationError) as emp_ctx:
            empty_emp.full_clean()
        for required_field in (
            'employee_id',
            'first_name',
            'last_name',
            'email',
            'phone_number',
            'job_title',
            'date_of_joining',
            'salary',
            'department',
        ):
            self.assertIn(required_field, emp_ctx.exception.message_dict)

        empty_profile = EmployeeProfile()
        with self.assertRaises(ValidationError) as prof_ctx:
            empty_profile.full_clean()
        for required_field in ('employee', 'address', 'date_of_birth', 'emergency_contact'):
            self.assertIn(required_field, prof_ctx.exception.message_dict)
        self.assertNotIn('profile_picture', prof_ctx.exception.message_dict)


class AuthenticationAndJWTTests(APITestCase):
    """Tests for user registration, JWT login, token refresh, logout, and auth enforcement."""

    def setUp(self):
        self.register_url = reverse('auth-register')
        self.login_url = reverse('auth-login')
        self.refresh_url = reverse('auth-token-refresh')
        self.logout_url = reverse('auth-logout')
        self.me_url = reverse('auth-me')
        self.change_password_url = reverse('auth-change-password')

    def test_register_login_refresh_and_logout_flow(self):
        register_payload = {
            'username': 'alice_dev',
            'email': 'alice@example.com',
            'first_name': 'Alice',
            'last_name': 'Walker',
            'password': 'StrongPassword123!',
            'password_confirm': 'StrongPassword123!',
        }
        reg_resp = self.client.post(self.register_url, register_payload, format='json')
        self.assertEqual(reg_resp.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', reg_resp.data)
        self.assertIn('refresh', reg_resp.data)
        self.assertEqual(reg_resp.data['user']['role'], 'employee')

        user = User.objects.get(username='alice_dev')
        self.assertNotEqual(user.password, 'StrongPassword123!')
        self.assertTrue(user.check_password('StrongPassword123!'))

        login_resp = self.client.post(
            self.login_url,
            {'username': 'alice_dev', 'password': 'StrongPassword123!'},
            format='json',
        )
        self.assertEqual(login_resp.status_code, status.HTTP_200_OK)
        access = login_resp.data['access']
        refresh = login_resp.data['refresh']

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')
        me_resp = self.client.get(self.me_url)
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data['username'], 'alice_dev')

        refresh_resp = self.client.post(self.refresh_url, {'refresh': refresh}, format='json')
        self.assertEqual(refresh_resp.status_code, status.HTTP_200_OK)
        new_refresh = refresh_resp.data['refresh']

        logout_resp = self.client.post(self.logout_url, {'refresh': new_refresh}, format='json')
        self.assertEqual(logout_resp.status_code, status.HTTP_200_OK)

        reused_resp = self.client.post(self.refresh_url, {'refresh': new_refresh}, format='json')
        self.assertEqual(reused_resp.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_register_rejects_mismatched_passwords_and_duplicate_email(self):
        bad_resp = self.client.post(
            self.register_url,
            {
                'username': 'bad_user',
                'email': 'bad@example.com',
                'password': 'StrongPassword123!',
                'password_confirm': 'DifferentPassword123!',
            },
            format='json',
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

        User.objects.create_user(username='existing', email='dup@example.com', password='StrongPassword123!')
        dup_resp = self.client.post(
            self.register_url,
            {
                'username': 'new_user',
                'email': 'DUP@example.com',
                'password': 'StrongPassword123!',
                'password_confirm': 'StrongPassword123!',
            },
            format='json',
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)

        # Duplicate username rejected
        dup_username_resp = self.client.post(
            self.register_url,
            {
                'username': 'EXISTING',
                'email': 'fresh@example.com',
                'password': 'StrongPassword123!',
                'password_confirm': 'StrongPassword123!',
            },
            format='json',
        )
        self.assertEqual(dup_username_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('username', dup_username_resp.data)

    def test_invalid_password_rejected_and_change_password_flow(self):
        user = User.objects.create_user(
            username='pwd_user',
            email='pwd@example.com',
            password='OldPassword123!',
        )
        # Wrong password rejected on login
        bad_login = self.client.post(
            self.login_url,
            {'username': 'pwd_user', 'password': 'WrongPassword!'},
            format='json',
        )
        self.assertEqual(bad_login.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=user)
        # Wrong old_password rejected
        bad_change = self.client.post(
            self.change_password_url,
            {'old_password': 'WrongPassword!', 'new_password': 'NewPassword123!'},
            format='json',
        )
        self.assertEqual(bad_change.status_code, status.HTTP_400_BAD_REQUEST)

        # Valid password change succeeds and never exposes password
        ok_change = self.client.post(
            self.change_password_url,
            {
                'old_password': 'OldPassword123!',
                'new_password': 'NewPassword123!',
                'new_password_confirm': 'NewPassword123!',
            },
            format='json',
        )
        self.assertEqual(ok_change.status_code, status.HTTP_200_OK)
        self.assertNotIn('password', ok_change.data)

        # Login succeeds with new password and fails with old password
        self.client.credentials()
        self.assertEqual(
            self.client.post(self.login_url, {'username': 'pwd_user', 'password': 'OldPassword123!'}, format='json').status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.client.post(self.login_url, {'username': 'pwd_user', 'password': 'NewPassword123!'}, format='json').status_code,
            status.HTTP_200_OK,
        )

    def test_unauthenticated_requests_are_rejected(self):
        resp = self.client.get('/api/employees/')
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class RoleBasedAccessControlTests(APITestCase):
    """Phase 5 tests verifying Admin, HR, and Employee permissions across all modules."""

    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        hr_group, _ = Group.objects.get_or_create(name='HR')
        emp_group, _ = Group.objects.get_or_create(name='Employee')

        self.admin = User.objects.create_superuser('rbac_admin', 'radmin@example.com', 'AdminPass123!')
        self.admin.groups.add(admin_group)

        self.hr_user = User.objects.create_user('rbac_hr', 'rhr@example.com', 'HrPass123!')
        self.hr_user.groups.add(hr_group)

        self.emp_user_1 = User.objects.create_user('rbac_emp1', 'remp1@example.com', 'EmpPass123!')
        self.emp_user_1.groups.add(emp_group)

        self.emp_user_2 = User.objects.create_user('rbac_emp2', 'remp2@example.com', 'EmpPass123!')
        self.emp_user_2.groups.add(emp_group)

        self.dept = Department.objects.create(name='Engineering', description='Core Eng')
        self.emp1 = Employee.objects.create(
            user=self.emp_user_1,
            employee_id='EMP901',
            first_name='Alice',
            last_name='One',
            email='remp1@example.com',
            phone_number='+15550900001',
            job_title='Developer',
            department=self.dept,
            date_of_joining='2024-01-01',
            salary='80000.00',
        )
        self.emp2 = Employee.objects.create(
            user=self.emp_user_2,
            employee_id='EMP902',
            first_name='Bob',
            last_name='Two',
            email='remp2@example.com',
            phone_number='+15550900002',
            job_title='Designer',
            department=self.dept,
            date_of_joining='2024-02-01',
            salary='75000.00',
        )
        self.leave2 = LeaveRequest.objects.create(
            employee=self.emp2,
            leave_type=LeaveRequest.LeaveType.CASUAL,
            start_date='2026-12-15',
            end_date='2026-12-16',
            reason='Personal leave',
        )

    def test_admin_can_manage_users_and_roles(self):
        self.client.force_authenticate(user=self.admin)
        create_user = self.client.post(
            '/api/auth/users/',
            {
                'username': 'new_hr_user',
                'email': 'newhr@example.com',
                'first_name': 'New',
                'last_name': 'HR',
                'role': 'hr',
                'password': 'StrongPassword123!',
            },
            format='json',
        )
        self.assertEqual(create_user.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_user.data['role'], 'hr')
        self.assertNotIn('password', create_user.data)

        uid = create_user.data['id']
        upd_user = self.client.patch(f'/api/auth/users/{uid}/', {'role': 'employee'}, format='json')
        self.assertEqual(upd_user.status_code, status.HTTP_200_OK)
        self.assertEqual(upd_user.data['role'], 'employee')

        del_user = self.client.delete(f'/api/auth/users/{uid}/')
        self.assertEqual(del_user.status_code, status.HTTP_204_NO_CONTENT)

    def test_hr_can_manage_employees_departments_attendance_leaves_but_not_admin_users(self):
        self.client.force_authenticate(user=self.hr_user)

        me_resp = self.client.get('/api/auth/me/')
        self.assertEqual(me_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(me_resp.data['role'], 'hr')

        self.assertEqual(self.client.get('/api/employees/').data['count'], 2)
        new_emp = self.client.post(
            '/api/employees/',
            {
                'employee_id': 'EMP903',
                'first_name': 'HR',
                'last_name': 'Onboarded',
                'email': 'onboard@example.com',
                'phone_number': '+15550900003',
                'job_title': 'Analyst',
                'department': self.dept.id,
                'date_of_joining': '2025-01-10',
                'salary': '70000.00',
            },
            format='json',
        )
        self.assertEqual(new_emp.status_code, status.HTTP_201_CREATED)

        new_dept = self.client.post('/api/departments/', {'name': 'HR Operations'}, format='json')
        self.assertEqual(new_dept.status_code, status.HTTP_201_CREATED)

        att_resp = self.client.post(
            '/api/attendance/',
            {'employee': self.emp1.id, 'attendance_date': '2026-12-09', 'status': 'Present'},
            format='json',
        )
        self.assertEqual(att_resp.status_code, status.HTTP_201_CREATED)

        approve_resp = self.client.post(f'/api/leaves/{self.leave2.id}/approve/', {}, format='json')
        self.assertEqual(approve_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(approve_resp.data['status'], 'Approved')

        self.assertEqual(self.client.get('/api/auth/users/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.post('/api/auth/users/', {'username': 'hack'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_employee_cannot_access_other_employee_records_via_url_id(self):
        self.client.force_authenticate(user=self.emp_user_1)

        self.assertEqual(self.client.get(f'/api/employees/{self.emp1.id}/').status_code, status.HTTP_200_OK)

        self.assertEqual(self.client.get(f'/api/employees/{self.emp2.id}/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get(f'/api/employees/{self.emp2.id}/profile/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.patch(f'/api/employees/{self.emp2.id}/', {'phone_number': '1234567890'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(self.client.get(f'/api/leaves/{self.leave2.id}/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get('/api/auth/users/').status_code, status.HTTP_403_FORBIDDEN)


class EmployeeAPITests(APITestCase):
    """Tests for Employee CRUD, EmployeeProfile endpoint, search/filtering, validation, and RBAC."""

    def setUp(self):
        self.admin = User.objects.create_superuser('admin_user', 'admin@example.com', 'AdminPass123!')
        self.emp_user_1 = User.objects.create_user('emp_one', 'emp1@example.com', 'EmpPass123!')
        self.emp_user_2 = User.objects.create_user('emp_two', 'emp2@example.com', 'EmpPass123!')

        self.eng_dept = Department.objects.create(name='Engineering', description='Software Engineering')
        self.hr_dept = Department.objects.create(name='Human Resources', description='People Ops')

        self.emp1 = Employee.objects.create(
            user=self.emp_user_1,
            employee_id='EMP101',
            first_name='Jane',
            last_name='Doe',
            email='emp1@example.com',
            phone_number='+15550100001',
            job_title='Senior Developer',
            department=self.eng_dept,
            date_of_joining='2023-03-01',
            salary='110000.00',
        )
        self.emp2 = Employee.objects.create(
            user=self.emp_user_2,
            employee_id='EMP102',
            first_name='Mark',
            last_name='Taylor',
            email='emp2@example.com',
            phone_number='+15550100002',
            job_title='HR Specialist',
            department=self.hr_dept,
            date_of_joining='2024-01-10',
            salary='75000.00',
        )

    def test_admin_can_create_retrieve_update_and_delete_employee(self):
        self.client.force_authenticate(user=self.admin)

        payload = {
            'employee_id': 'EMP103',
            'first_name': 'Clara',
            'last_name': 'Oswald',
            'email': 'clara@example.com',
            'phone_number': '+15550100003',
            'job_title': 'QA Engineer',
            'department': self.eng_dept.id,
            'date_of_joining': '2025-02-01',
            'salary': '85000.00',
            'employment_status': 'Active',
        }
        create_resp = self.client.post('/api/employees/', payload, format='json')
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        emp_id = create_resp.data['id']
        self.assertEqual(
            create_resp.data['department'],
            {'id': self.eng_dept.id, 'name': self.eng_dept.name},
        )
        self.assertIsNone(create_resp.data['profile'])

        # Create profile via endpoint
        prof_resp = self.client.post(
            f'/api/employees/{emp_id}/profile/',
            {
                'address': '300 Maple Rd',
                'date_of_birth': '1995-11-23',
                'emergency_contact': '+15550109999',
            },
            format='json',
        )
        self.assertEqual(prof_resp.status_code, status.HTTP_201_CREATED)

        # List employees
        list_resp = self.client.get('/api/employees/')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 3)

        # Retrieve one employee
        get_resp = self.client.get(f'/api/employees/{emp_id}/')
        self.assertEqual(get_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(get_resp.data['email'], 'clara@example.com')
        self.assertEqual(get_resp.data['profile']['address'], '300 Maple Rd')

        # Full update (PUT)
        put_payload = {
            'employee_id': 'EMP103',
            'first_name': 'Clara',
            'last_name': 'Oswald-Updated',
            'email': 'clara.updated@example.com',
            'phone_number': '+15550100099',
            'job_title': 'Senior QA Engineer',
            'department': self.hr_dept.id,
            'date_of_joining': '2025-02-01',
            'salary': '95000.00',
            'employment_status': 'On Leave',
        }
        put_resp = self.client.put(f'/api/employees/{emp_id}/', put_payload, format='json')
        self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(put_resp.data['last_name'], 'Oswald-Updated')
        self.assertEqual(put_resp.data['department'], {'id': self.hr_dept.id, 'name': self.hr_dept.name})
        self.assertEqual(put_resp.data['employment_status'], 'On Leave')

        # Partial update (PATCH) leaves other fields unchanged
        patch_resp = self.client.patch(
            f'/api/employees/{emp_id}/',
            {'job_title': 'Lead QA Engineer'},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data['job_title'], 'Lead QA Engineer')
        self.assertEqual(patch_resp.data['salary'], '95000.00')
        self.assertEqual(patch_resp.data['last_name'], 'Oswald-Updated')

        # Delete employee
        del_resp = self.client.delete(f'/api/employees/{emp_id}/')
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Employee.objects.filter(id=emp_id).exists())

    def test_create_employee_with_optional_nested_profile(self):
        self.client.force_authenticate(user=self.admin)
        payload = {
            'employee_id': 'EMP104',
            'first_name': 'Rahul',
            'last_name': 'Kumar',
            'email': 'rahul@example.com',
            'phone_number': '9876543210',
            'job_title': 'Python Developer',
            'salary': '35000.00',
            'department': self.eng_dept.id,
            'date_of_joining': '2025-03-01',
            'employment_status': 'Active',
            'profile': {
                'address': '12 MG Road',
                'date_of_birth': '1996-04-12',
                'emergency_contact': '9876500000',
            },
        }
        resp = self.client.post('/api/employees/', payload, format='json')
        self.assertEqual(resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(resp.data['department']['name'], 'Engineering')
        self.assertEqual(resp.data['profile']['address'], '12 MG Road')

    def test_invalid_inputs_and_nonexistent_employee_handling(self):
        self.client.force_authenticate(user=self.admin)

        # Invalid salary (zero and negative)
        zero_salary = self.client.post(
            '/api/employees/',
            {
                'employee_id': 'EMP150',
                'first_name': 'Test',
                'last_name': 'Salary',
                'email': 'zerosal@example.com',
                'phone_number': '+15550100150',
                'job_title': 'Intern',
                'department': self.eng_dept.id,
                'date_of_joining': '2025-01-01',
                'salary': '0.00',
            },
            format='json',
        )
        self.assertEqual(zero_salary.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('salary', zero_salary.data)

        neg_salary = self.client.post(
            '/api/employees/',
            {
                'employee_id': 'EMP151',
                'first_name': 'Test',
                'last_name': 'NegSalary',
                'email': 'negsal@example.com',
                'phone_number': '+15550100151',
                'job_title': 'Intern',
                'department': self.eng_dept.id,
                'date_of_joining': '2025-01-01',
                'salary': '-500.00',
            },
            format='json',
        )
        self.assertEqual(neg_salary.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('salary', neg_salary.data)

        # Invalid employee ID format
        bad_emp_id = self.client.post(
            '/api/employees/',
            {
                'employee_id': 'EMP 999!!',
                'first_name': 'Bad',
                'last_name': 'Id',
                'email': 'badid@example.com',
                'phone_number': '+15550100152',
                'job_title': 'Developer',
                'department': self.eng_dept.id,
                'date_of_joining': '2025-01-01',
                'salary': '50000.00',
            },
            format='json',
        )
        self.assertEqual(bad_emp_id.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('employee_id', bad_emp_id.data)

        # Nonexistent department
        bad_dept = self.client.post(
            '/api/employees/',
            {
                'employee_id': 'EMP153',
                'first_name': 'Bad',
                'last_name': 'Dept',
                'email': 'baddept@example.com',
                'phone_number': '+15550100153',
                'job_title': 'Developer',
                'department': 999999,
                'date_of_joining': '2025-01-01',
                'salary': '50000.00',
            },
            format='json',
        )
        self.assertEqual(bad_dept.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('department', bad_dept.data)

        # Nonexistent employee retrieve & delete return 404
        self.assertEqual(self.client.get('/api/employees/999999/').status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete('/api/employees/999999/').status_code, status.HTTP_404_NOT_FOUND)

    def test_duplicate_email_duplicate_employee_id_and_invalid_email_rejected(self):
        self.client.force_authenticate(user=self.admin)

        dup_email_payload = {
            'employee_id': 'EMP199',
            'first_name': 'Duplicate',
            'last_name': 'Email',
            'email': 'EMP1@EXAMPLE.COM',
            'phone_number': '+15550100099',
            'job_title': 'Analyst',
            'department': self.eng_dept.id,
            'date_of_joining': '2024-05-01',
            'salary': '65000.00',
        }
        dup_resp = self.client.post('/api/employees/', dup_email_payload, format='json')
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', dup_resp.data)

        dup_id_payload = {**dup_email_payload, 'employee_id': 'emp101', 'email': 'unique_emp@example.com'}
        dup_id_resp = self.client.post('/api/employees/', dup_id_payload, format='json')
        self.assertEqual(dup_id_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('employee_id', dup_id_resp.data)

        bad_email_payload = {**dup_email_payload, 'email': 'not-an-email'}
        bad_resp = self.client.post('/api/employees/', bad_email_payload, format='json')
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', bad_resp.data)

    def test_search_filter_and_pagination(self):
        self.client.force_authenticate(user=self.admin)

        # Search by name, email, and employee_id
        search_resp = self.client.get('/api/employees/?search=Jane')
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(search_resp.data['count'], 1)
        self.assertEqual(search_resp.data['results'][0]['email'], 'emp1@example.com')

        search_emp_id = self.client.get('/api/employees/?search=EMP102')
        self.assertEqual(search_emp_id.status_code, status.HTTP_200_OK)
        self.assertEqual(search_emp_id.data['count'], 1)

        # Filter by department and employment_status
        filter_resp = self.client.get(
            f'/api/employees/?department={self.hr_dept.id}&employment_status=Active'
        )
        self.assertEqual(filter_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(filter_resp.data['count'], 1)
        self.assertEqual(filter_resp.data['results'][0]['email'], 'emp2@example.com')

        # Pagination (default PAGE_SIZE = 10)
        for i in range(10):
            Employee.objects.create(
                employee_id=f'EMP5{i:02d}',
                first_name=f'Paged{i}',
                last_name='User',
                email=f'paged{i}@example.com',
                phone_number=f'+155505000{i:02d}',
                job_title='Engineer',
                department=self.eng_dept,
                date_of_joining='2025-01-01',
                salary='70000.00',
            )
        page1 = self.client.get('/api/employees/')
        self.assertEqual(page1.status_code, status.HTTP_200_OK)
        self.assertEqual(page1.data['count'], 12)
        self.assertEqual(len(page1.data['results']), 10)
        self.assertIsNotNone(page1.data['next'])

        page2 = self.client.get('/api/employees/?page=2')
        self.assertEqual(page2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(page2.data['results']), 2)

    def test_employee_role_permissions_protect_private_data(self):
        self.client.force_authenticate(user=self.emp_user_1)

        list_resp = self.client.get('/api/employees/')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 1)
        self.assertEqual(list_resp.data['results'][0]['id'], self.emp1.id)

        other_resp = self.client.get(f'/api/employees/{self.emp2.id}/')
        self.assertEqual(other_resp.status_code, status.HTTP_403_FORBIDDEN)

        self_ok = self.client.patch(
            f'/api/employees/{self.emp1.id}/',
            {'phone_number': '+15559998888'},
            format='json',
        )
        self.assertEqual(self_ok.status_code, status.HTTP_200_OK)

        self_bad = self.client.patch(
            f'/api/employees/{self.emp1.id}/',
            {'salary': '250000.00'},
            format='json',
        )
        self.assertEqual(self_bad.status_code, status.HTTP_403_FORBIDDEN)

        create_resp = self.client.post('/api/employees/', {}, format='json')
        self.assertEqual(create_resp.status_code, status.HTTP_403_FORBIDDEN)
        del_resp = self.client.delete(f'/api/employees/{self.emp1.id}/')
        self.assertEqual(del_resp.status_code, status.HTTP_403_FORBIDDEN)


class SeedDataCommandTests(APITestCase):
    """Tests for the sample data seeding management command."""

    def test_seed_data_command_is_idempotent(self):
        call_command('seed_data')
        self.assertEqual(Department.objects.count(), 4)
        self.assertEqual(Employee.objects.count(), 10)
        self.assertEqual(EmployeeProfile.objects.count(), 10)
        self.assertEqual(Attendance.objects.count(), 50)
        self.assertEqual(LeaveRequest.objects.count(), 4)

        call_command('seed_data')
        self.assertEqual(Department.objects.count(), 4)
        self.assertEqual(Employee.objects.count(), 10)
        self.assertEqual(EmployeeProfile.objects.count(), 10)
        self.assertEqual(Attendance.objects.count(), 50)
        self.assertEqual(LeaveRequest.objects.count(), 4)


class DashboardAnalyticsTests(APITestCase):
    """Phase 8 tests for Admin, HR, and Employee dashboards, calculations, empty DB, and isolation."""

    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        hr_group, _ = Group.objects.get_or_create(name='HR')
        emp_group, _ = Group.objects.get_or_create(name='Employee')

        self.admin = User.objects.create_superuser('dash_admin', 'dashadmin@example.com', 'AdminPass123!')
        self.admin.groups.add(admin_group)

        self.hr_user = User.objects.create_user('dash_hr', 'dashhr@example.com', 'HrPass123!')
        self.hr_user.groups.add(hr_group)

        self.emp_user_1 = User.objects.create_user('dash_emp1', 'dashemp1@example.com', 'EmpPass123!')
        self.emp_user_1.groups.add(emp_group)

        self.emp_user_2 = User.objects.create_user('dash_emp2', 'dashemp2@example.com', 'EmpPass123!')
        self.emp_user_2.groups.add(emp_group)

    def test_empty_database_dashboards_and_role_access(self):
        # Unauthenticated rejected
        self.assertEqual(self.client.get('/api/dashboard/admin/').status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get('/api/dashboard/hr/').status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(self.client.get('/api/dashboard/employee/').status_code, status.HTTP_401_UNAUTHORIZED)

        # Admin dashboard on empty DB
        self.client.force_authenticate(user=self.admin)
        admin_resp = self.client.get('/api/dashboard/admin/')
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_resp.data['total_employees'], 0)
        self.assertEqual(admin_resp.data['total_departments'], 0)
        self.assertEqual(admin_resp.data['pending_leave_count'], 0)
        self.assertEqual(admin_resp.data['monthly_attendance_trends'], [])

        # HR cannot access Admin dashboard, can access HR dashboard on empty DB
        self.client.force_authenticate(user=self.hr_user)
        self.assertEqual(self.client.get('/api/dashboard/admin/').status_code, status.HTTP_403_FORBIDDEN)
        hr_resp = self.client.get('/api/dashboard/hr/')
        self.assertEqual(hr_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(hr_resp.data['employee_overview']['total_employees'], 0)
        self.assertEqual(hr_resp.data['pending_leave_count'], 0)

        # Employee cannot access Admin or HR dashboards, can access Employee dashboard on empty DB
        self.client.force_authenticate(user=self.emp_user_1)
        self.assertEqual(self.client.get('/api/dashboard/admin/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get('/api/dashboard/hr/').status_code, status.HTTP_403_FORBIDDEN)
        emp_resp = self.client.get('/api/dashboard/employee/')
        self.assertEqual(emp_resp.status_code, status.HTTP_200_OK)
        self.assertIsNone(emp_resp.data['own_profile_summary'])
        self.assertIsNone(emp_resp.data['today_attendance'])
        self.assertIsNone(emp_resp.data['leave_balance'])
        self.assertEqual(emp_resp.data['recent_leave_applications'], [])

    def test_dashboard_calculations_and_employee_isolation(self):
        today = timezone.localdate()
        eng = Department.objects.create(name='Engineering')
        hr_dept = Department.objects.create(name='HR')

        emp1 = Employee.objects.create(
            user=self.emp_user_1,
            employee_id='EMP001',
            first_name='Alice',
            last_name='Dash',
            email='dashemp1@example.com',
            phone_number='+15550101001',
            job_title='Developer',
            department=eng,
            date_of_joining=date(2024, 1, 1),
            salary=Decimal('90000.00'),
            employment_status=Employee.EmploymentStatus.ACTIVE,
        )
        EmployeeProfile.objects.create(
            employee=emp1,
            address='101 Dash Blvd',
            date_of_birth=date(1994, 4, 10),
            emergency_contact='+15550999001',
        )
        emp2 = Employee.objects.create(
            user=self.emp_user_2,
            employee_id='EMP002',
            first_name='Bob',
            last_name='Private',
            email='dashemp2@example.com',
            phone_number='+15550101002',
            job_title='Specialist',
            department=hr_dept,
            date_of_joining=date(2024, 2, 1),
            salary=Decimal('75000.00'),
            employment_status=Employee.EmploymentStatus.INACTIVE,
        )

        Attendance.objects.create(
            employee=emp1,
            attendance_date=today,
            check_in=time(9, 0),
            check_out=time(17, 0),
            status=Attendance.Status.PRESENT,
        )
        Attendance.objects.create(
            employee=emp2,
            attendance_date=today,
            status=Attendance.Status.ABSENT,
        )

        LeaveRequest.objects.create(
            employee=emp1,
            leave_type=LeaveRequest.LeaveType.CASUAL,
            start_date=date(2026, 12, 20),
            end_date=date(2026, 12, 21),
            reason='Own pending leave',
            status=LeaveRequest.Status.PENDING,
        )
        LeaveRequest.objects.create(
            employee=emp2,
            leave_type=LeaveRequest.LeaveType.SICK,
            start_date=date(2026, 12, 22),
            end_date=date(2026, 12, 24),
            reason='Private sick leave of emp2',
            status=LeaveRequest.Status.APPROVED,
            reviewed_by=self.hr_user,
        )

        # Admin Dashboard assertions + bounded query count (no N+1)
        self.client.force_authenticate(user=self.admin)
        with CaptureQueriesContext(connection) as queries:
            admin_resp = self.client.get('/api/dashboard/admin/')
        self.assertEqual(admin_resp.status_code, status.HTTP_200_OK)
        self.assertLessEqual(len(queries), 10)
        self.assertEqual(admin_resp.data['total_employees'], 2)
        self.assertEqual(admin_resp.data['active_employees'], 1)
        self.assertEqual(admin_resp.data['inactive_employees'], 1)
        self.assertEqual(admin_resp.data['total_departments'], 2)
        self.assertEqual(admin_resp.data['today_attendance_summary']['present'], 1)
        self.assertEqual(admin_resp.data['today_attendance_summary']['absent'], 1)
        self.assertEqual(admin_resp.data['pending_leave_count'], 1)
        self.assertEqual(len(admin_resp.data['department_employee_counts']), 2)
        self.assertEqual(len(admin_resp.data['recent_employee_registrations']), 2)
        self.assertGreaterEqual(len(admin_resp.data['monthly_attendance_trends']), 1)

        # HR Dashboard assertions
        self.client.force_authenticate(user=self.hr_user)
        hr_resp = self.client.get('/api/dashboard/hr/')
        self.assertEqual(hr_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(hr_resp.data['employee_overview']['total_employees'], 2)
        self.assertEqual(hr_resp.data['today_attendance']['total_marked'], 2)
        self.assertEqual(hr_resp.data['pending_leave_count'], 1)
        self.assertEqual(len(hr_resp.data['recent_leave_applications']), 2)
        self.assertEqual(len(hr_resp.data['monthly_attendance_summaries']), 2)

        # Employee Dashboard assertions & strict isolation
        self.client.force_authenticate(user=self.emp_user_1)
        emp_resp = self.client.get('/api/dashboard/employee/')
        self.assertEqual(emp_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(emp_resp.data['own_profile_summary']['employee_id'], 'EMP001')
        self.assertEqual(emp_resp.data['own_profile_summary']['profile']['address'], '101 Dash Blvd')
        self.assertEqual(emp_resp.data['today_attendance']['total_working_hours'], '8.00')
        self.assertEqual(emp_resp.data['monthly_attendance_summary']['present_days'], 1)
        self.assertEqual(emp_resp.data['leave_summary']['total_applications'], 1)
        self.assertEqual(emp_resp.data['leave_summary']['pending'], 1)
        self.assertEqual(len(emp_resp.data['recent_leave_applications']), 1)
        self.assertIsNone(emp_resp.data['leave_balance'])
        # Ensure emp2's private info never appears in emp1's dashboard payload
        serialized_body = str(emp_resp.data)
        self.assertNotIn('EMP002', serialized_body)
        self.assertNotIn('dashemp2@example.com', serialized_body)
        self.assertNotIn('Private sick leave of emp2', serialized_body)


class ReportingAndExportTests(APITestCase):
    """Phase 9 tests for reporting APIs, filters, CSV/Excel exports, and role permissions."""

    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        hr_group, _ = Group.objects.get_or_create(name='HR')
        emp_group, _ = Group.objects.get_or_create(name='Employee')

        self.admin = User.objects.create_superuser('rep_admin', 'repadmin@example.com', 'AdminPass123!')
        self.admin.groups.add(admin_group)

        self.hr_user = User.objects.create_user('rep_hr', 'rephr@example.com', 'HrPass123!')
        self.hr_user.groups.add(hr_group)

        self.emp_user = User.objects.create_user('rep_emp', 'repemp@example.com', 'EmpPass123!')
        self.emp_user.groups.add(emp_group)

        self.eng = Department.objects.create(name='Engineering')
        self.fin = Department.objects.create(name='Finance')

        self.emp1 = Employee.objects.create(
            user=self.emp_user,
            employee_id='EMP601',
            first_name='Grace',
            last_name='Hopper',
            email='grace@example.com',
            phone_number='+15550600001',
            job_title='Principal Engineer',
            department=self.eng,
            date_of_joining=date(2024, 3, 15),
            salary=Decimal('130000.00'),
            employment_status=Employee.EmploymentStatus.ACTIVE,
        )
        self.emp2 = Employee.objects.create(
            employee_id='EMP602',
            first_name='Alan',
            last_name='Turing',
            email='alan@example.com',
            phone_number='+15550600002',
            job_title='Financial Analyst',
            department=self.fin,
            date_of_joining=date(2025, 6, 1),
            salary=Decimal('95000.00'),
            employment_status=Employee.EmploymentStatus.INACTIVE,
        )

        Attendance.objects.create(
            employee=self.emp1,
            attendance_date=date(2026, 12, 1),
            check_in=time(9, 0),
            check_out=time(17, 30),
            status=Attendance.Status.PRESENT,
            remarks='Full day',
        )
        Attendance.objects.create(
            employee=self.emp2,
            attendance_date=date(2026, 12, 2),
            status=Attendance.Status.ABSENT,
        )

        LeaveRequest.objects.create(
            employee=self.emp1,
            leave_type=LeaveRequest.LeaveType.CASUAL,
            start_date=date(2026, 12, 15),
            end_date=date(2026, 12, 16),
            reason='Annual break',
            status=LeaveRequest.Status.APPROVED,
            reviewed_by=self.hr_user,
        )

    def test_reporting_endpoints_restricted_to_admin_and_hr(self):
        endpoints = [
            '/api/reports/employees/',
            '/api/reports/departments/',
            '/api/reports/attendance/',
            '/api/reports/attendance/monthly/?year=2026&month=12',
            '/api/reports/leaves/',
            '/api/reports/export/employees/',
            '/api/reports/export/attendance/',
        ]
        # Unauthenticated -> 401
        for url in endpoints:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_401_UNAUTHORIZED)

        # Employee -> 403
        self.client.force_authenticate(user=self.emp_user)
        for url in endpoints:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_403_FORBIDDEN)

        # HR -> 200
        self.client.force_authenticate(user=self.hr_user)
        for url in endpoints:
            self.assertEqual(self.client.get(url).status_code, status.HTTP_200_OK)

    def test_report_filters_date_validation_and_privacy(self):
        self.client.force_authenticate(user=self.admin)

        # Employee directory & joining-date report
        emp_rep = self.client.get(
            f'/api/reports/employees/?department={self.eng.id}&employment_status=Active&joining_date_from=2024-01-01&joining_date_to=2024-12-31'
        )
        self.assertEqual(emp_rep.status_code, status.HTTP_200_OK)
        self.assertEqual(emp_rep.data['count'], 1)
        row = emp_rep.data['results'][0]
        self.assertEqual(row['employee_id'], 'EMP601')
        self.assertNotIn('salary', row)
        self.assertNotIn('password', row)

        # Invalid date range rejected
        bad_range = self.client.get('/api/reports/attendance/?date_from=2026-12-10&date_to=2026-12-01')
        self.assertEqual(bad_range.status_code, status.HTTP_400_BAD_REQUEST)

        # Department-wise report
        dept_rep = self.client.get('/api/reports/departments/')
        self.assertEqual(dept_rep.status_code, status.HTTP_200_OK)
        self.assertEqual(dept_rep.data['count'], 2)

        # Monthly attendance report
        monthly_rep = self.client.get(
            f'/api/reports/attendance/monthly/?year=2026&month=12&department={self.eng.id}'
        )
        self.assertEqual(monthly_rep.status_code, status.HTTP_200_OK)
        self.assertEqual(monthly_rep.data['count'], 1)
        self.assertEqual(monthly_rep.data['results'][0]['present_days'], 1)

        # Leave report
        leave_rep = self.client.get('/api/reports/leaves/?status=Approved&leave_type=Casual')
        self.assertEqual(leave_rep.status_code, status.HTTP_200_OK)
        self.assertEqual(leave_rep.data['count'], 1)

    def test_csv_and_excel_exports(self):
        self.client.force_authenticate(user=self.hr_user)

        # Employees CSV
        emp_csv = self.client.get('/api/reports/export/employees/?export_format=csv')
        self.assertEqual(emp_csv.status_code, status.HTTP_200_OK)
        self.assertIn('text/csv', emp_csv['Content-Type'])
        self.assertIn('employees_report_', emp_csv['Content-Disposition'])
        csv_rows = list(csv.reader(StringIO(emp_csv.content.decode('utf-8'))))
        self.assertEqual(csv_rows[0], [
            'Employee ID', 'Full Name', 'Email', 'Phone Number',
            'Job Title', 'Department', 'Date of Joining', 'Employment Status',
        ])
        self.assertEqual(len(csv_rows), 3)
        self.assertNotIn('130000.00', emp_csv.content.decode('utf-8'))

        # Employees XLSX
        emp_xlsx = self.client.get('/api/reports/export/employees/?export_format=xlsx')
        self.assertEqual(emp_xlsx.status_code, status.HTTP_200_OK)
        self.assertIn('spreadsheetml.sheet', emp_xlsx['Content-Type'])
        wb_emp = load_workbook(filename=BytesIO(emp_xlsx.content))
        ws_emp = wb_emp.active
        self.assertEqual([cell.value for cell in ws_emp[1]], [
            'Employee ID', 'Full Name', 'Email', 'Phone Number',
            'Job Title', 'Department', 'Date of Joining', 'Employment Status',
        ])
        self.assertEqual(ws_emp.cell(row=2, column=1).value, 'EMP601')

        # Attendance CSV & XLSX with date filter
        att_csv = self.client.get(
            '/api/reports/export/attendance/?export_format=csv&date_from=2026-12-01&date_to=2026-12-01'
        )
        self.assertEqual(att_csv.status_code, status.HTTP_200_OK)
        att_csv_rows = list(csv.reader(StringIO(att_csv.content.decode('utf-8'))))
        self.assertEqual(len(att_csv_rows), 2)
        self.assertEqual(att_csv_rows[1][0], 'EMP601')
        self.assertEqual(att_csv_rows[1][7], '8.50')

        att_xlsx = self.client.get('/api/reports/export/attendance/?export_format=xlsx')
        self.assertEqual(att_xlsx.status_code, status.HTTP_200_OK)
        wb_att = load_workbook(filename=BytesIO(att_xlsx.content))
        ws_att = wb_att.active
        self.assertEqual(ws_att.max_row, 3)

        # Invalid export format rejected
        bad_fmt = self.client.get('/api/reports/export/employees/?export_format=pdf')
        self.assertEqual(bad_fmt.status_code, status.HTTP_400_BAD_REQUEST)


class FrontendServingTests(APITestCase):
    """Verify the Django-served SPA shell renders cleanly at root URL."""

    def test_frontend_home_page_renders(self):
        resp = self.client.get('/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        html = resp.content.decode('utf-8')
        self.assertIn('PeopleCore EMS', html)
        self.assertIn('js/app.js', html)
        self.assertIn('css/styles.css', html)
