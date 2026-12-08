from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from rest_framework import status
from rest_framework.test import APITestCase

from attendance.models import Attendance
from departments.models import Department
from employees.models import Employee
from .models import Leave

User = get_user_model()


class LeaveAPITests(APITestCase):
    """Phase 7 tests for Leave application, validation, overlaps, review, cancel, summary, and RBAC."""

    def setUp(self):
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        hr_group, _ = Group.objects.get_or_create(name='HR')
        emp_group, _ = Group.objects.get_or_create(name='Employee')

        self.admin = User.objects.create_superuser('leave_admin', 'ladmin@example.com', 'AdminPass123!')
        self.admin.groups.add(admin_group)

        self.hr_user = User.objects.create_user('leave_hr', 'lhr@example.com', 'HrPass123!')
        self.hr_user.groups.add(hr_group)

        self.emp_user_1 = User.objects.create_user('leave_emp1', 'lemp1@example.com', 'EmpPass123!')
        self.emp_user_1.groups.add(emp_group)

        self.emp_user_2 = User.objects.create_user('leave_emp2', 'lemp2@example.com', 'EmpPass123!')
        self.emp_user_2.groups.add(emp_group)

        self.dept = Department.objects.create(name='Product')

        self.emp1 = Employee.objects.create(
            user=self.emp_user_1,
            employee_id='EMP401',
            first_name='Olivia',
            last_name='Bennett',
            email='lemp1@example.com',
            phone_number='+15550400001',
            job_title='Product Manager',
            department=self.dept,
            date_of_joining='2022-09-01',
            salary='105000.00',
        )
        self.emp2 = Employee.objects.create(
            user=self.emp_user_2,
            employee_id='EMP402',
            first_name='Ethan',
            last_name='Brooks',
            email='lemp2@example.com',
            phone_number='+15550400002',
            job_title='Designer',
            department=self.dept,
            date_of_joining='2023-01-15',
            salary='88000.00',
        )
        self.hr_emp = Employee.objects.create(
            user=self.hr_user,
            employee_id='EMP403',
            first_name='Clara',
            last_name='HR',
            email='lhr@example.com',
            phone_number='+15550400003',
            job_title='HR Specialist',
            department=self.dept,
            date_of_joining='2023-02-01',
            salary='82000.00',
        )

    def test_leave_creation_date_validation_and_overlap_prevention(self):
        self.client.force_authenticate(user=self.emp_user_1)

        # Employee cannot apply on behalf of another employee
        spoof = self.client.post(
            '/api/leaves/',
            {
                'employee': self.emp2.id,
                'leave_type': 'Casual',
                'start_date': '2026-12-10',
                'end_date': '2026-12-11',
                'reason': 'Spoof attempt',
            },
            format='json',
        )
        self.assertEqual(spoof.status_code, status.HTTP_403_FORBIDDEN)

        # Valid application
        ok_resp = self.client.post(
            '/api/leaves/',
            {
                'leave_type': 'Casual',
                'start_date': '2026-12-10',
                'end_date': '2026-12-12',
                'reason': 'Year-end travel',
            },
            format='json',
        )
        self.assertEqual(ok_resp.status_code, status.HTTP_201_CREATED)
        self.assertEqual(ok_resp.data['status'], 'Pending')
        self.assertEqual(ok_resp.data['duration_days'], 3)
        self.assertIsNotNone(ok_resp.data['applied_at'])

        # Invalid date range (end_date < start_date)
        bad_range = self.client.post(
            '/api/leaves/',
            {
                'leave_type': 'Sick',
                'start_date': '2026-12-20',
                'end_date': '2026-12-18',
                'reason': 'Invalid dates',
            },
            format='json',
        )
        self.assertEqual(bad_range.status_code, status.HTTP_400_BAD_REQUEST)

        # Overlapping range must be rejected
        overlap_resp = self.client.post(
            '/api/leaves/',
            {
                'leave_type': 'Earned',
                'start_date': '2026-12-11',
                'end_date': '2026-12-14',
                'reason': 'Overlapping leave',
            },
            format='json',
        )
        self.assertEqual(overlap_resp.status_code, status.HTTP_400_BAD_REQUEST)

    def test_leave_approval_rejection_audit_trail_and_immutability(self):
        leave1 = Leave.objects.create(
            employee=self.emp1,
            leave_type=Leave.LeaveType.SICK,
            start_date='2026-12-22',
            end_date='2026-12-23',
            reason='Medical recovery',
        )
        leave2 = Leave.objects.create(
            employee=self.emp2,
            leave_type=Leave.LeaveType.EARNED,
            start_date='2026-12-24',
            end_date='2026-12-26',
            reason='Holiday trip',
        )

        # Employee cannot approve own leave
        self.client.force_authenticate(user=self.emp_user_1)
        self.assertEqual(
            self.client.patch(f'/api/leaves/{leave1.id}/', {'status': 'Approved'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # HR approves leave1 via PATCH with audit trail
        self.client.force_authenticate(user=self.hr_user)
        hr_approve = self.client.patch(
            f'/api/leaves/{leave1.id}/',
            {'status': 'Approved', 'review_comment': 'Get well soon'},
            format='json',
        )
        self.assertEqual(hr_approve.status_code, status.HTTP_200_OK)
        self.assertEqual(hr_approve.data['status'], 'Approved')
        self.assertEqual(hr_approve.data['reviewed_by'], self.hr_user.id)
        self.assertEqual(hr_approve.data['review_comment'], 'Get well soon')
        self.assertIsNotNone(hr_approve.data['reviewed_at'])

        # Approving leave must NOT automatically create Attendance rows
        self.assertEqual(Attendance.objects.filter(employee=self.emp1).count(), 0)

        # Cannot modify or re-review an already approved leave
        re_review = self.client.patch(
            f'/api/leaves/{leave1.id}/',
            {'status': 'Rejected'},
            format='json',
        )
        self.assertEqual(re_review.status_code, status.HTTP_400_BAD_REQUEST)

        # Admin rejects leave2 via PATCH
        self.client.force_authenticate(user=self.admin)
        admin_reject = self.client.patch(
            f'/api/leaves/{leave2.id}/',
            {'status': 'Rejected', 'review_comment': 'Staffing conflict'},
            format='json',
        )
        self.assertEqual(admin_reject.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_reject.data['status'], 'Rejected')
        self.assertEqual(admin_reject.data['reviewed_by'], self.admin.id)

        # HR cannot approve their own leave application
        hr_own_leave = Leave.objects.create(
            employee=self.hr_emp,
            leave_type=Leave.LeaveType.CASUAL,
            start_date='2026-12-29',
            end_date='2026-12-30',
            reason='HR own leave',
        )
        self.client.force_authenticate(user=self.hr_user)
        self.assertEqual(
            self.client.patch(f'/api/leaves/{hr_own_leave.id}/', {'status': 'Approved'}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_leave_cancellation_and_reapply(self):
        leave = Leave.objects.create(
            employee=self.emp1,
            leave_type=Leave.LeaveType.CASUAL,
            start_date='2026-12-15',
            end_date='2026-12-16',
            reason='Errands',
        )

        # Another employee cannot cancel emp1's leave
        self.client.force_authenticate(user=self.emp_user_2)
        self.assertEqual(
            self.client.post(f'/api/leaves/{leave.id}/cancel/', {}, format='json').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # Owner cancels pending leave
        self.client.force_authenticate(user=self.emp_user_1)
        cancel_resp = self.client.post(f'/api/leaves/{leave.id}/cancel/', {}, format='json')
        self.assertEqual(cancel_resp.status_code, status.HTTP_200_OK)
        self.assertEqual(cancel_resp.data['status'], 'Cancelled')

        # Cannot cancel an already cancelled leave
        self.assertEqual(
            self.client.post(f'/api/leaves/{leave.id}/cancel/', {}, format='json').status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        # Can re-apply for the same dates after cancellation
        reapply = self.client.post(
            '/api/leaves/',
            {
                'leave_type': 'Unpaid',
                'start_date': '2026-12-15',
                'end_date': '2026-12-16',
                'reason': 'Re-applying',
            },
            format='json',
        )
        self.assertEqual(reapply.status_code, status.HTTP_201_CREATED)

    def test_my_leaves_summary_and_employee_data_isolation(self):
        l1 = Leave.objects.create(
            employee=self.emp1,
            leave_type=Leave.LeaveType.CASUAL,
            start_date='2026-12-01',
            end_date='2026-12-02',
            reason='Break',
            status=Leave.Status.APPROVED,
            reviewed_by=self.hr_user,
        )
        Leave.objects.create(
            employee=self.emp1,
            leave_type=Leave.LeaveType.SICK,
            start_date='2026-12-05',
            end_date='2026-12-05',
            reason='Checkup',
            status=Leave.Status.PENDING,
        )
        l2 = Leave.objects.create(
            employee=self.emp2,
            leave_type=Leave.LeaveType.EARNED,
            start_date='2026-12-10',
            end_date='2026-12-12',
            reason='Vacation',
            status=Leave.Status.APPROVED,
            reviewed_by=self.admin,
        )

        # Employee sees only own leaves via /my-leaves/ and /leaves/
        self.client.force_authenticate(user=self.emp_user_1)
        self.assertEqual(self.client.get('/api/leaves/').data['count'], 2)
        my_leaves = self.client.get('/api/leaves/my-leaves/')
        self.assertEqual(my_leaves.status_code, status.HTTP_200_OK)
        self.assertEqual(my_leaves.data['count'], 2)

        # Employee summary shows only own counts (2 days approved)
        my_summary = self.client.get('/api/leaves/summary/')
        self.assertEqual(my_summary.status_code, status.HTTP_200_OK)
        self.assertEqual(my_summary.data['total_applications'], 2)
        self.assertEqual(my_summary.data['approved'], 1)
        self.assertEqual(my_summary.data['pending'], 1)
        self.assertEqual(my_summary.data['total_approved_days'], 2)

        # Employee cannot inspect emp2's leave detail or emp2's summary
        self.assertEqual(self.client.get(f'/api/leaves/{l2.id}/').status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get(f'/api/leaves/summary/?employee={self.emp2.id}').status_code,
            status.HTTP_403_FORBIDDEN,
        )

        # HR sees organization-wide summary and can retrieve any leave
        self.client.force_authenticate(user=self.hr_user)
        self.assertEqual(self.client.get(f'/api/leaves/{l1.id}/').status_code, status.HTTP_200_OK)
        hr_summary = self.client.get('/api/leaves/summary/')
        self.assertEqual(hr_summary.status_code, status.HTTP_200_OK)
        self.assertEqual(hr_summary.data['total_applications'], 3)
        self.assertEqual(hr_summary.data['total_approved_days'], 5)
