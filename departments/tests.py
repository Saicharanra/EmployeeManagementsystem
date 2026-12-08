from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.test import APITestCase

from employees.models import Employee
from .models import Department

User = get_user_model()


class DepartmentAPITests(APITestCase):
    """Tests for Phase 4 Department CRUD, employees listing, statistics, validation, and RBAC."""

    def setUp(self):
        self.admin = User.objects.create_superuser('dept_admin', 'dadmin@example.com', 'AdminPass123!')
        self.employee_user = User.objects.create_user('dept_emp', 'demp@example.com', 'EmpPass123!')
        self.dept = Department.objects.create(name='Engineering', description='Product Engineering')

    def test_department_required_fields_and_timestamps(self):
        self.assertIsNotNone(self.dept.created_at)
        self.assertIsNotNone(self.dept.updated_at)
        self.assertEqual(str(self.dept), 'Engineering')

        blank_dept = Department(name='')
        with self.assertRaises(ValidationError) as ctx:
            blank_dept.full_clean()
        self.assertIn('name', ctx.exception.message_dict)

    def test_department_listing_search_and_pagination(self):
        self.client.force_authenticate(user=self.admin)
        for i in range(11):
            Department.objects.create(name=f'Unit {i:02d}', description=f'Unit {i} description')

        list_resp = self.client.get('/api/departments/')
        self.assertEqual(list_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(list_resp.data['count'], 12)
        self.assertEqual(len(list_resp.data['results']), 10)
        self.assertIn('employee_count', list_resp.data['results'][0])

        search_resp = self.client.get('/api/departments/?search=Engineering')
        self.assertEqual(search_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(search_resp.data['count'], 1)
        self.assertEqual(search_resp.data['results'][0]['name'], 'Engineering')

    def test_create_retrieve_update_partial_update_and_delete_department(self):
        self.client.force_authenticate(user=self.admin)

        # Create
        create_resp = self.client.post(
            '/api/departments/',
            {'name': 'Finance', 'description': 'Corporate Finance'},
            format='json',
        )
        self.assertEqual(create_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_resp.data['employee_count'], 0)
        self.assertIn('created_at', create_resp.data)
        self.assertIn('updated_at', create_resp.data)
        dept_id = create_resp.data['id']

        # Duplicate name (case-insensitive) should fail
        dup_resp = self.client.post(
            '/api/departments/',
            {'name': 'finance', 'description': 'Duplicate'},
            format='json',
        )
        self.assertEqual(dup_resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('name', dup_resp.data)

        # Detail retrieval
        detail_resp = self.client.get(f'/api/departments/{dept_id}/')
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data['name'], 'Finance')

        # Full update (PUT)
        put_resp = self.client.put(
            f'/api/departments/{dept_id}/',
            {'name': 'Finance & Accounting', 'description': 'Updated description'},
            format='json',
        )
        self.assertEqual(put_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(put_resp.data['name'], 'Finance & Accounting')

        # Partial update (PATCH)
        patch_resp = self.client.patch(
            f'/api/departments/{dept_id}/',
            {'description': 'Patched description only'},
            format='json',
        )
        self.assertEqual(patch_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(patch_resp.data['name'], 'Finance & Accounting')
        self.assertEqual(patch_resp.data['description'], 'Patched description only')

        # Delete empty department succeeds
        del_resp = self.client.delete(f'/api/departments/{dept_id}/')
        self.assertEqual(del_resp.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Department.objects.filter(id=dept_id).exists())

    def test_cannot_delete_department_with_employees_and_can_assign_employees(self):
        self.client.force_authenticate(user=self.admin)
        dept2 = Department.objects.create(name='Marketing', description='Growth')
        emp = Employee.objects.create(
            user=self.employee_user,
            employee_id='EMP201',
            first_name='Nina',
            last_name='Patel',
            email='nina@example.com',
            phone_number='+15550200001',
            job_title='Developer',
            department=self.dept,
            date_of_joining='2024-02-01',
            salary='90000.00',
        )

        # Deletion blocked with 400 and employee preserved
        blocked_del = self.client.delete(f'/api/departments/{self.dept.id}/')
        self.assertEqual(blocked_del.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(Employee.objects.filter(id=emp.id).exists())

        # Reassign employee to dept2
        assign_resp = self.client.post(
            f'/api/departments/{dept2.id}/assign-employee/',
            {'employee_id': emp.id},
            format='json',
        )
        self.assertEqual(assign_resp.status_code, status.HTTP_200_OK)

        detail_resp = self.client.get(f'/api/departments/{dept2.id}/')
        self.assertEqual(detail_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_resp.data['employee_count'], 1)
        self.assertEqual(len(detail_resp.data['employees']), 1)

        # Now empty department can be deleted
        allowed_del = self.client.delete(f'/api/departments/{self.dept.id}/')
        self.assertEqual(allowed_del.status_code, status.HTTP_204_NO_CONTENT)

    def test_department_employees_endpoint_and_pagination(self):
        self.client.force_authenticate(user=self.admin)
        for i in range(11):
            Employee.objects.create(
                employee_id=f'EMP7{i:02d}',
                first_name=f'Member{i}',
                last_name='Eng',
                email=f'member{i}@example.com',
                phone_number=f'+155507000{i:02d}',
                job_title='Software Engineer',
                department=self.dept,
                date_of_joining='2025-01-10',
                salary='80000.00',
                employment_status=Employee.EmploymentStatus.ACTIVE,
            )

        resp = self.client.get(f'/api/departments/{self.dept.id}/employees/')
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(resp.data['count'], 11)
        self.assertEqual(len(resp.data['results']), 10)
        first = resp.data['results'][0]
        for field in ('employee_id', 'full_name', 'email', 'job_title', 'employment_status'):
            self.assertIn(field, first)
        self.assertNotIn('salary', first)

    def test_department_statistics_aggregation(self):
        Employee.objects.create(
            employee_id='EMP801',
            first_name='Active1',
            last_name='User',
            email='act1@example.com',
            phone_number='+15550800001',
            job_title='Dev',
            department=self.dept,
            date_of_joining='2025-01-01',
            salary='80000.00',
            employment_status=Employee.EmploymentStatus.ACTIVE,
        )
        Employee.objects.create(
            employee_id='EMP802',
            first_name='Active2',
            last_name='User',
            email='act2@example.com',
            phone_number='+15550800002',
            job_title='Dev',
            department=self.dept,
            date_of_joining='2025-01-01',
            salary='82000.00',
            employment_status=Employee.EmploymentStatus.ACTIVE,
        )
        Employee.objects.create(
            employee_id='EMP803',
            first_name='Inactive1',
            last_name='User',
            email='inact1@example.com',
            phone_number='+15550800003',
            job_title='QA',
            department=self.dept,
            date_of_joining='2024-01-01',
            salary='70000.00',
            employment_status=Employee.EmploymentStatus.INACTIVE,
        )
        Employee.objects.create(
            employee_id='EMP804',
            first_name='Leave1',
            last_name='User',
            email='leave1@example.com',
            phone_number='+15550800004',
            job_title='PM',
            department=self.dept,
            date_of_joining='2024-06-01',
            salary='95000.00',
            employment_status=Employee.EmploymentStatus.ON_LEAVE,
        )

        self.client.force_authenticate(user=self.employee_user)
        stats_resp = self.client.get(f'/api/departments/{self.dept.id}/statistics/')
        self.assertEqual(stats_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(stats_resp.data['department_name'], 'Engineering')
        self.assertEqual(stats_resp.data['total_employees'], 4)
        self.assertEqual(stats_resp.data['active_employees'], 2)
        self.assertEqual(stats_resp.data['inactive_employees'], 1)
        self.assertEqual(stats_resp.data['on_leave_employees'], 1)

    def test_invalid_department_id_returns_404(self):
        self.client.force_authenticate(user=self.admin)
        self.assertEqual(self.client.get('/api/departments/999999/').status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get('/api/departments/999999/employees/').status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.get('/api/departments/999999/statistics/').status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(self.client.delete('/api/departments/999999/').status_code, status.HTTP_404_NOT_FOUND)

    def test_non_admin_cannot_create_or_delete_department(self):
        self.client.force_authenticate(user=self.employee_user)
        self.assertEqual(self.client.get('/api/departments/').status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.client.post('/api/departments/', {'name': 'Sales'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            self.client.delete(f'/api/departments/{self.dept.id}/').status_code,
            status.HTTP_403_FORBIDDEN,
        )
