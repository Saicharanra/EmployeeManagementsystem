from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from employees.models import Employee
from employees.permissions import IsAdminOrAttendanceOwner, IsAdminOrHR, is_admin_or_hr
from .filters import AttendanceFilter
from .models import Attendance
from .serializers import (
    AttendanceSerializer,
    AttendanceSummaryItemSerializer,
    CheckInSerializer,
    CheckOutSerializer,
)


def _parse_year_month(request):
    """Parse and validate optional year/month query parameters using timezone-aware local date."""
    today = timezone.localdate()
    try:
        year = int(request.query_params.get('year', today.year))
        month = int(request.query_params.get('month', today.month))
    except (TypeError, ValueError) as exc:
        raise ValidationError({'detail': 'Year and month must be valid integers.'}) from exc

    if not (1 <= month <= 12):
        raise ValidationError({'month': 'Month must be between 1 and 12.'})
    if year < 1900 or year > 2100:
        raise ValidationError({'year': 'Year must be between 1900 and 2100.'})
    return year, month


def _aggregate_employee_summary(queryset, employee, year, month):
    """Aggregate attendance counts and working hours for a single employee."""
    agg = queryset.filter(
        employee=employee,
        attendance_date__year=year,
        attendance_date__month=month,
    ).aggregate(
        total_working_days=Count('id'),
        present_days=Count('id', filter=Q(status=Attendance.Status.PRESENT)),
        absent_days=Count('id', filter=Q(status=Attendance.Status.ABSENT)),
        half_days=Count('id', filter=Q(status=Attendance.Status.HALF_DAY)),
        leave_days=Count('id', filter=Q(status=Attendance.Status.ON_LEAVE)),
        total_working_hours=Coalesce(Sum('total_working_hours'), Decimal('0.00')),
    )
    return {
        'employee_id': employee.id,
        'employee_code': employee.employee_id,
        'employee_name': employee.full_name,
        'employee_email': employee.email,
        'year': year,
        'month': month,
        'total_working_days': agg['total_working_days'],
        'present_days': agg['present_days'],
        'absent_days': agg['absent_days'],
        'half_days': agg['half_days'],
        'leave_days': agg['leave_days'],
        'total_working_hours': agg['total_working_hours'],
    }


@extend_schema_view(
    list=extend_schema(
        tags=['Attendance'],
        summary='List attendance records',
        description='HR/Admin view all attendance records; Employees view only their own records.',
        parameters=[
            OpenApiParameter(name='employee', description='Filter by employee ID', required=False, type=int),
            OpenApiParameter(name='attendance_date', description='Filter by exact date (YYYY-MM-DD)', required=False, type=str),
            OpenApiParameter(name='date_from', description='Filter from date (YYYY-MM-DD)', required=False, type=str),
            OpenApiParameter(name='date_to', description='Filter to date (YYYY-MM-DD)', required=False, type=str),
            OpenApiParameter(name='status', description='Filter by status (Present, Absent, Half Day, On Leave)', required=False, type=str),
        ],
    ),
    create=extend_schema(
        tags=['Attendance'],
        summary='Create or record attendance (HR/Admin)',
        description='HR and Admin can create or correct attendance records for any employee.',
    ),
    retrieve=extend_schema(
        tags=['Attendance'],
        summary='Retrieve an attendance record',
        description='Retrieve a specific attendance entry (HR/Admin or record owner).',
    ),
    partial_update=extend_schema(
        tags=['Attendance'],
        summary='Update an attendance record (HR/Admin)',
        description='Update attendance details, times, or status and recalculate working hours.',
    ),
    update=extend_schema(
        tags=['Attendance'],
        summary='Replace an attendance record (HR/Admin)',
        description='Full update of an attendance record.',
    ),
    destroy=extend_schema(
        tags=['Attendance'],
        summary='Delete an attendance record (HR/Admin)',
        description='Delete an attendance record. Restricted to Admin and HR.',
    ),
)
class AttendanceViewSet(viewsets.ModelViewSet):
    """REST API endpoints for daily check-in/check-out, attendance CRUD, and reporting."""

    serializer_class = AttendanceSerializer
    permission_classes = [IsAdminOrAttendanceOwner]
    filterset_class = AttendanceFilter
    search_fields = ('employee__employee_id', 'employee__first_name', 'employee__last_name', 'employee__email', 'remarks')
    ordering_fields = ('id', 'attendance_date', 'status', 'total_working_hours', 'created_at')

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Attendance.objects.none()
        base_qs = Attendance.objects.select_related('employee', 'employee__department').all()
        if self.action == 'list' and not is_admin_or_hr(self.request.user):
            return base_qs.filter(employee__user=self.request.user)
        return base_qs

    def _get_linked_employee(self, request):
        employee = getattr(request.user, 'employee_profile', None)
        if not employee:
            raise ValidationError({'detail': 'No employee profile is linked to this user account.'})
        if 'employee' in request.data and str(request.data.get('employee')) != str(employee.id):
            raise PermissionDenied('You cannot submit check-in or check-out for another employee.')
        return employee

    @extend_schema(
        tags=['Attendance'],
        summary='Employee check-in',
        description='Record daily check-in for the authenticated employee. Prevents duplicate check-ins on the same date.',
        request=CheckInSerializer,
        responses={201: AttendanceSerializer},
    )
    @action(detail=False, methods=['post'], url_path='check-in', permission_classes=[permissions.IsAuthenticated])
    def check_in(self, request):
        employee = self._get_linked_employee(request)
        serializer = CheckInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        target_date = serializer.validated_data.get('attendance_date') or timezone.localdate()
        check_in_time = serializer.validated_data.get('check_in') or timezone.localtime().time()
        remarks = serializer.validated_data.get('remarks', '')

        if Attendance.objects.filter(employee=employee, attendance_date=target_date).exists():
            raise ValidationError(
                {'detail': f'Attendance has already been checked in for {target_date}.'}
            )

        record = Attendance.objects.create(
            employee=employee,
            attendance_date=target_date,
            check_in=check_in_time,
            status=Attendance.Status.PRESENT,
            remarks=remarks,
        )
        return Response(AttendanceSerializer(record).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=['Attendance'],
        summary='Employee check-out',
        description='Record daily check-out for an existing check-in, validate sequence, and calculate working hours.',
        request=CheckOutSerializer,
        responses={200: AttendanceSerializer},
    )
    @action(detail=False, methods=['post'], url_path='check-out', permission_classes=[permissions.IsAuthenticated])
    def check_out(self, request):
        employee = self._get_linked_employee(request)
        serializer = CheckOutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        target_date = serializer.validated_data.get('attendance_date') or timezone.localdate()
        check_out_time = serializer.validated_data.get('check_out') or timezone.localtime().time()

        record = Attendance.objects.filter(employee=employee, attendance_date=target_date).first()
        if not record or record.check_in is None:
            raise ValidationError({'detail': f'No check-in record found for {target_date}. Please check in first.'})
        if record.check_out is not None:
            raise ValidationError({'detail': f'Check-out has already been recorded for {target_date}.'})
        if check_out_time <= record.check_in:
            raise ValidationError({'check_out': 'Check-out time must be later than check-in time.'})

        record.check_out = check_out_time
        if 'remarks' in serializer.validated_data:
            record.remarks = serializer.validated_data['remarks']
        record.save()
        return Response(AttendanceSerializer(record).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=['Attendance'],
        summary='Get own monthly attendance summary',
        description='Returns attendance counts and total working hours for the authenticated employee.',
        parameters=[
            OpenApiParameter(name='year', description='Target year (defaults to current year)', required=False, type=int),
            OpenApiParameter(name='month', description='Target month 1-12 (defaults to current month)', required=False, type=int),
        ],
        responses={200: AttendanceSummaryItemSerializer},
    )
    @action(detail=False, methods=['get'], url_path='my-summary', permission_classes=[permissions.IsAuthenticated])
    def my_summary(self, request):
        employee = getattr(request.user, 'employee_profile', None)
        if not employee:
            raise ValidationError({'detail': 'No employee profile is linked to this user account.'})
        year, month = _parse_year_month(request)
        summary = _aggregate_employee_summary(Attendance.objects.all(), employee, year, month)
        return Response(summary, status=status.HTTP_200_OK)

    @extend_schema(
        tags=['Attendance'],
        summary='Generate monthly attendance report (HR/Admin)',
        description='Aggregates working days, status counts, and total working hours per employee for a month.',
        parameters=[
            OpenApiParameter(name='year', description='Target year (defaults to current year)', required=False, type=int),
            OpenApiParameter(name='month', description='Target month 1-12 (defaults to current month)', required=False, type=int),
            OpenApiParameter(name='employee', description='Optional employee ID filter', required=False, type=int),
            OpenApiParameter(name='department', description='Optional department ID filter', required=False, type=int),
        ],
        responses={200: AttendanceSummaryItemSerializer(many=True)},
    )
    @action(detail=False, methods=['get'], url_path='monthly-report', permission_classes=[IsAdminOrHR])
    def monthly_report(self, request):
        year, month = _parse_year_month(request)
        qs = Attendance.objects.filter(attendance_date__year=year, attendance_date__month=month)

        employee_param = request.query_params.get('employee')
        department_param = request.query_params.get('department')
        if employee_param:
            try:
                qs = qs.filter(employee_id=int(employee_param))
            except ValueError as exc:
                raise ValidationError({'employee': 'Employee ID must be an integer.'}) from exc
        if department_param:
            try:
                qs = qs.filter(employee__department_id=int(department_param))
            except ValueError as exc:
                raise ValidationError({'department': 'Department ID must be an integer.'}) from exc

        aggregated = (
            qs.values(
                'employee_id',
                'employee__employee_id',
                'employee__first_name',
                'employee__last_name',
                'employee__email',
            )
            .annotate(
                total_working_days=Count('id'),
                present_days=Count('id', filter=Q(status=Attendance.Status.PRESENT)),
                absent_days=Count('id', filter=Q(status=Attendance.Status.ABSENT)),
                half_days=Count('id', filter=Q(status=Attendance.Status.HALF_DAY)),
                leave_days=Count('id', filter=Q(status=Attendance.Status.ON_LEAVE)),
                total_working_hours=Coalesce(Sum('total_working_hours'), Decimal('0.00')),
            )
            .order_by('employee__employee_id', 'employee__last_name')
        )

        results = [
            {
                'employee_id': row['employee_id'],
                'employee_code': row['employee__employee_id'],
                'employee_name': f"{row['employee__first_name']} {row['employee__last_name']}".strip(),
                'employee_email': row['employee__email'],
                'year': year,
                'month': month,
                'total_working_days': row['total_working_days'],
                'present_days': row['present_days'],
                'absent_days': row['absent_days'],
                'half_days': row['half_days'],
                'leave_days': row['leave_days'],
                'total_working_hours': row['total_working_hours'],
            }
            for row in aggregated
        ]
        return Response({'year': year, 'month': month, 'count': len(results), 'results': results}, status=status.HTTP_200_OK)

    @extend_schema(
        tags=['Attendance'],
        summary='Get monthly attendance summary for a specific employee',
        description='HR/Admin can inspect any employee summary; employees can inspect only their own ID.',
        parameters=[
            OpenApiParameter(name='year', description='Target year (defaults to current year)', required=False, type=int),
            OpenApiParameter(name='month', description='Target month 1-12 (defaults to current month)', required=False, type=int),
        ],
        responses={200: AttendanceSummaryItemSerializer},
    )
    @action(
        detail=False,
        methods=['get'],
        url_path=r'employee/(?P<employee_id>\d+)/summary',
        permission_classes=[permissions.IsAuthenticated],
    )
    def employee_summary(self, request, employee_id=None):
        employee = get_object_or_404(Employee, pk=employee_id)
        if not is_admin_or_hr(request.user) and employee.user_id != request.user.id:
            raise PermissionDenied('You do not have permission to view another employee attendance summary.')
        year, month = _parse_year_month(request)
        summary = _aggregate_employee_summary(Attendance.objects.all(), employee, year, month)
        return Response(summary, status=status.HTTP_200_OK)
