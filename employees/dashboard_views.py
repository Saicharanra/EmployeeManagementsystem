from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce, TruncMonth
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from attendance.models import Attendance
from departments.models import Department
from leaves.models import Leave
from .dashboard_serializers import (
    AdminDashboardSerializer,
    EmployeeDashboardSerializer,
    HRDashboardSerializer,
)
from .models import Employee, EmployeeProfile
from .permissions import IsAdmin, IsAdminOrHR


def _get_employee_overview_counts():
    """Aggregate employee headcount metrics in a single SQL query."""
    return Employee.objects.aggregate(
        total_employees=Count('id'),
        active_employees=Count('id', filter=Q(employment_status=Employee.EmploymentStatus.ACTIVE)),
        inactive_employees=Count('id', filter=Q(employment_status=Employee.EmploymentStatus.INACTIVE)),
        on_leave_employees=Count('id', filter=Q(employment_status=Employee.EmploymentStatus.ON_LEAVE)),
    )


def _get_department_employee_counts():
    """Fetch department-wise employee counts in a single annotated query."""
    rows = (
        Department.objects.annotate(employee_count=Count('employees'))
        .values('id', 'name', 'employee_count')
        .order_by('name')
    )
    return list(rows)


def _get_today_attendance_summary(today):
    """Aggregate today's attendance breakdown in a single SQL query."""
    agg = Attendance.objects.filter(attendance_date=today).aggregate(
        total_marked=Count('id'),
        present=Count('id', filter=Q(status=Attendance.Status.PRESENT)),
        absent=Count('id', filter=Q(status=Attendance.Status.ABSENT)),
        half_day=Count('id', filter=Q(status=Attendance.Status.HALF_DAY)),
        on_leave=Count('id', filter=Q(status=Attendance.Status.ON_LEAVE)),
    )
    return {
        'date': today.isoformat(),
        **agg,
    }


def _serialize_leave_brief(leave):
    return {
        'id': leave.id,
        'employee_id': leave.employee_id,
        'employee_code': leave.employee.employee_id,
        'employee_name': leave.employee.full_name,
        'leave_type': leave.leave_type,
        'start_date': leave.start_date.isoformat(),
        'end_date': leave.end_date.isoformat(),
        'duration_days': leave.duration_days,
        'status': leave.status,
        'applied_at': leave.applied_at,
    }


class AdminDashboardView(APIView):
    """Role-specific analytics dashboard for Administrators."""

    permission_classes = [IsAdmin]
    serializer_class = AdminDashboardSerializer

    @extend_schema(
        tags=['Dashboard'],
        summary='Get Admin dashboard analytics',
        description='Returns organization-wide employee counts, department headcounts, attendance trends, and pending leaves.',
        responses={200: AdminDashboardSerializer},
    )
    def get(self, request):
        today = timezone.localdate()
        emp_counts = _get_employee_overview_counts()
        dept_counts = _get_department_employee_counts()
        today_att = _get_today_attendance_summary(today)

        pending_qs = (
            Leave.objects.select_related('employee')
            .filter(status=Leave.Status.PENDING)
            .order_by('-applied_at')
        )
        pending_count = Leave.objects.filter(status=Leave.Status.PENDING).count()
        pending_list = [_serialize_leave_brief(item) for item in pending_qs[:5]]

        recent_employees = [
            {
                'id': emp.id,
                'employee_id': emp.employee_id,
                'full_name': emp.full_name,
                'email': emp.email,
                'job_title': emp.job_title,
                'department_name': emp.department.name,
                'employment_status': emp.employment_status,
                'created_at': emp.created_at,
            }
            for emp in Employee.objects.select_related('department').order_by('-created_at')[:5]
        ]

        trend_rows = (
            Attendance.objects.annotate(month=TruncMonth('attendance_date'))
            .values('month')
            .annotate(
                total_records=Count('id'),
                present=Count('id', filter=Q(status=Attendance.Status.PRESENT)),
                absent=Count('id', filter=Q(status=Attendance.Status.ABSENT)),
                half_day=Count('id', filter=Q(status=Attendance.Status.HALF_DAY)),
                on_leave=Count('id', filter=Q(status=Attendance.Status.ON_LEAVE)),
                total_working_hours=Coalesce(Sum('total_working_hours'), Decimal('0.00')),
            )
            .order_by('-month')[:6]
        )
        monthly_trends = [
            {
                'month': row['month'].strftime('%Y-%m') if row['month'] else None,
                'total_records': row['total_records'],
                'present': row['present'],
                'absent': row['absent'],
                'half_day': row['half_day'],
                'on_leave': row['on_leave'],
                'total_working_hours': str(row['total_working_hours']),
            }
            for row in trend_rows
        ]

        return Response(
            {
                **emp_counts,
                'total_departments': len(dept_counts),
                'today_attendance_summary': today_att,
                'pending_leave_count': pending_count,
                'pending_leave_applications': pending_list,
                'department_employee_counts': dept_counts,
                'recent_employee_registrations': recent_employees,
                'monthly_attendance_trends': monthly_trends,
            },
            status=status.HTTP_200_OK,
        )


class HRDashboardView(APIView):
    """Role-specific workforce operations dashboard for HR and Admin."""

    permission_classes = [IsAdminOrHR]
    serializer_class = HRDashboardSerializer

    @extend_schema(
        tags=['Dashboard'],
        summary='Get HR dashboard analytics',
        description='Returns employee overview, department counts, today attendance, pending leave approvals, and monthly summaries.',
        responses={200: HRDashboardSerializer},
    )
    def get(self, request):
        today = timezone.localdate()
        emp_overview = _get_employee_overview_counts()
        dept_counts = _get_department_employee_counts()
        today_att = _get_today_attendance_summary(today)

        pending_count = Leave.objects.filter(status=Leave.Status.PENDING).count()
        pending_approvals = [
            _serialize_leave_brief(item)
            for item in Leave.objects.select_related('employee')
            .filter(status=Leave.Status.PENDING)
            .order_by('start_date', '-applied_at')[:10]
        ]
        recent_leaves = [
            _serialize_leave_brief(item)
            for item in Leave.objects.select_related('employee').order_by('-applied_at')[:10]
        ]

        monthly_rows = (
            Attendance.objects.filter(
                attendance_date__year=today.year,
                attendance_date__month=today.month,
            )
            .values(
                'employee_id',
                'employee__employee_id',
                'employee__first_name',
                'employee__last_name',
            )
            .annotate(
                total_working_days=Count('id'),
                present_days=Count('id', filter=Q(status=Attendance.Status.PRESENT)),
                absent_days=Count('id', filter=Q(status=Attendance.Status.ABSENT)),
                half_days=Count('id', filter=Q(status=Attendance.Status.HALF_DAY)),
                leave_days=Count('id', filter=Q(status=Attendance.Status.ON_LEAVE)),
                total_working_hours=Coalesce(Sum('total_working_hours'), Decimal('0.00')),
            )
            .order_by('employee__employee_id')
        )
        monthly_summaries = [
            {
                'employee_id': row['employee_id'],
                'employee_code': row['employee__employee_id'],
                'employee_name': f"{row['employee__first_name']} {row['employee__last_name']}".strip(),
                'year': today.year,
                'month': today.month,
                'total_working_days': row['total_working_days'],
                'present_days': row['present_days'],
                'absent_days': row['absent_days'],
                'half_days': row['half_days'],
                'leave_days': row['leave_days'],
                'total_working_hours': str(row['total_working_hours']),
            }
            for row in monthly_rows
        ]

        return Response(
            {
                'employee_overview': emp_overview,
                'department_employee_counts': dept_counts,
                'today_attendance': today_att,
                'pending_leave_count': pending_count,
                'pending_leave_approvals': pending_approvals,
                'recent_leave_applications': recent_leaves,
                'monthly_attendance_summaries': monthly_summaries,
            },
            status=status.HTTP_200_OK,
        )


class EmployeeDashboardView(APIView):
    """Personal self-service dashboard scoped strictly to the authenticated employee."""

    permission_classes = [permissions.IsAuthenticated]
    serializer_class = EmployeeDashboardSerializer

    @extend_schema(
        tags=['Dashboard'],
        summary='Get Employee personal dashboard',
        description='Returns only the authenticated employee own profile, attendance summary, and leave applications.',
        responses={200: EmployeeDashboardSerializer},
    )
    def get(self, request):
        today = timezone.localdate()
        employee = (
            Employee.objects.select_related('department', 'profile')
            .filter(user=request.user)
            .first()
        )

        if not employee:
            return Response(
                {
                    'own_profile_summary': None,
                    'today_attendance': None,
                    'monthly_attendance_summary': {
                        'year': today.year,
                        'month': today.month,
                        'total_working_days': 0,
                        'present_days': 0,
                        'absent_days': 0,
                        'half_days': 0,
                        'leave_days': 0,
                        'total_working_hours': '0.00',
                    },
                    'leave_balance': None,
                    'leave_balance_note': (
                        'Leave entitlement quotas are not configured; showing leave usage summary instead.'
                    ),
                    'leave_summary': {
                        'total_applications': 0,
                        'pending': 0,
                        'approved': 0,
                        'rejected': 0,
                        'cancelled': 0,
                        'total_approved_days': 0,
                    },
                    'recent_leave_applications': [],
                },
                status=status.HTTP_200_OK,
            )

        try:
            profile_obj = employee.profile
            profile_data = {
                'address': profile_obj.address,
                'date_of_birth': profile_obj.date_of_birth.isoformat(),
                'emergency_contact': profile_obj.emergency_contact,
            }
        except EmployeeProfile.DoesNotExist:
            profile_data = None

        own_profile = {
            'id': employee.id,
            'employee_id': employee.employee_id,
            'full_name': employee.full_name,
            'email': employee.email,
            'phone_number': employee.phone_number,
            'job_title': employee.job_title,
            'department_name': employee.department.name,
            'date_of_joining': employee.date_of_joining.isoformat(),
            'employment_status': employee.employment_status,
            'profile': profile_data,
        }

        today_record = Attendance.objects.filter(employee=employee, attendance_date=today).first()
        today_attendance = (
            {
                'id': today_record.id,
                'attendance_date': today_record.attendance_date.isoformat(),
                'check_in': today_record.check_in.isoformat() if today_record.check_in else None,
                'check_out': today_record.check_out.isoformat() if today_record.check_out else None,
                'status': today_record.status,
                'total_working_hours': str(today_record.total_working_hours),
            }
            if today_record
            else None
        )

        monthly_agg = Attendance.objects.filter(
            employee=employee,
            attendance_date__year=today.year,
            attendance_date__month=today.month,
        ).aggregate(
            total_working_days=Count('id'),
            present_days=Count('id', filter=Q(status=Attendance.Status.PRESENT)),
            absent_days=Count('id', filter=Q(status=Attendance.Status.ABSENT)),
            half_days=Count('id', filter=Q(status=Attendance.Status.HALF_DAY)),
            leave_days=Count('id', filter=Q(status=Attendance.Status.ON_LEAVE)),
            total_working_hours=Coalesce(Sum('total_working_hours'), Decimal('0.00')),
        )

        leave_counts = Leave.objects.filter(employee=employee).aggregate(
            total_applications=Count('id'),
            pending=Count('id', filter=Q(status=Leave.Status.PENDING)),
            approved=Count('id', filter=Q(status=Leave.Status.APPROVED)),
            rejected=Count('id', filter=Q(status=Leave.Status.REJECTED)),
            cancelled=Count('id', filter=Q(status=Leave.Status.CANCELLED)),
        )
        approved_leaves = Leave.objects.filter(employee=employee, status=Leave.Status.APPROVED).only(
            'start_date', 'end_date'
        )
        total_approved_days = sum(item.duration_days for item in approved_leaves)

        recent_leaves = [
            {
                'id': item.id,
                'leave_type': item.leave_type,
                'start_date': item.start_date.isoformat(),
                'end_date': item.end_date.isoformat(),
                'duration_days': item.duration_days,
                'status': item.status,
                'review_comment': item.review_comment,
                'applied_at': item.applied_at,
                'reviewed_at': item.reviewed_at,
            }
            for item in Leave.objects.filter(employee=employee).order_by('-applied_at')[:5]
        ]

        return Response(
            {
                'own_profile_summary': own_profile,
                'today_attendance': today_attendance,
                'monthly_attendance_summary': {
                    'year': today.year,
                    'month': today.month,
                    'total_working_days': monthly_agg['total_working_days'],
                    'present_days': monthly_agg['present_days'],
                    'absent_days': monthly_agg['absent_days'],
                    'half_days': monthly_agg['half_days'],
                    'leave_days': monthly_agg['leave_days'],
                    'total_working_hours': str(monthly_agg['total_working_hours']),
                },
                'leave_balance': None,
                'leave_balance_note': (
                    'Leave entitlement quotas are not configured; showing leave usage summary instead.'
                ),
                'leave_summary': {
                    **leave_counts,
                    'total_approved_days': total_approved_days,
                },
                'recent_leave_applications': recent_leaves,
            },
            status=status.HTTP_200_OK,
        )
