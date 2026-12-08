import csv
from decimal import Decimal
from io import BytesIO

from django.db.models import Count, Q, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.utils import timezone
from django.utils.dateparse import parse_date
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from openpyxl import Workbook
from openpyxl.styles import Font
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from attendance.models import Attendance
from departments.models import Department
from employees.models import Employee
from employees.permissions import IsAdminOrHR
from leaves.models import Leave
from .report_serializers import (
    AttendanceReportSerializer,
    DepartmentReportSerializer,
    EmployeeDirectoryReportSerializer,
    LeaveReportSerializer,
    MonthlyAttendanceReportRowSerializer,
)


def _parse_date_range(request, start_key='date_from', end_key='date_to'):
    """Parse and validate optional date range query parameters."""
    raw_start = request.query_params.get(start_key)
    raw_end = request.query_params.get(end_key)
    start_date = None
    end_date = None

    if raw_start:
        start_date = parse_date(raw_start)
        if start_date is None:
            raise ValidationError({start_key: 'Invalid date format. Use YYYY-MM-DD.'})
    if raw_end:
        end_date = parse_date(raw_end)
        if end_date is None:
            raise ValidationError({end_key: 'Invalid date format. Use YYYY-MM-DD.'})
    if start_date and end_date and start_date > end_date:
        raise ValidationError({end_key: f'{end_key} must be on or after {start_key}.'})
    return start_date, end_date


def _parse_int_param(request, key):
    raw = request.query_params.get(key)
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError as exc:
        raise ValidationError({key: f'{key} must be a valid integer.'}) from exc


def _filter_employees_queryset(request):
    """Build filtered Employee directory queryset with select_related department."""
    qs = Employee.objects.select_related('department').order_by('employee_id', 'last_name', 'first_name')

    dept_id = _parse_int_param(request, 'department')
    if dept_id is not None:
        qs = qs.filter(department_id=dept_id)

    emp_status = request.query_params.get('employment_status')
    if emp_status:
        valid_statuses = {choice[0] for choice in Employee.EmploymentStatus.choices}
        if emp_status not in valid_statuses:
            raise ValidationError({'employment_status': f'Invalid status. Choose from {", ".join(sorted(valid_statuses))}.'})
        qs = qs.filter(employment_status=emp_status)

    join_from, join_to = _parse_date_range(request, 'joining_date_from', 'joining_date_to')
    # Also allow date_from / date_to as aliases on employee/joining-date reports
    alt_from, alt_to = _parse_date_range(request, 'date_from', 'date_to')
    effective_from = join_from or alt_from
    effective_to = join_to or alt_to

    if effective_from:
        qs = qs.filter(date_of_joining__gte=effective_from)
    if effective_to:
        qs = qs.filter(date_of_joining__lte=effective_to)

    search = request.query_params.get('search')
    if search:
        qs = qs.filter(
            Q(employee_id__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
            | Q(job_title__icontains=search)
        )
    return qs


def _filter_attendance_queryset(request):
    """Build filtered Attendance queryset with select_related employee and department."""
    qs = Attendance.objects.select_related('employee', 'employee__department').order_by(
        '-attendance_date', 'employee__employee_id'
    )

    date_from, date_to = _parse_date_range(request, 'date_from', 'date_to')
    if date_from:
        qs = qs.filter(attendance_date__gte=date_from)
    if date_to:
        qs = qs.filter(attendance_date__lte=date_to)

    dept_id = _parse_int_param(request, 'department')
    if dept_id is not None:
        qs = qs.filter(employee__department_id=dept_id)

    employee_id = _parse_int_param(request, 'employee')
    if employee_id is not None:
        qs = qs.filter(employee_id=employee_id)

    emp_status = request.query_params.get('employment_status')
    if emp_status:
        qs = qs.filter(employee__employment_status=emp_status)

    att_status = request.query_params.get('status')
    if att_status:
        qs = qs.filter(status=att_status)

    return qs


def _get_export_format(request):
    fmt = (
        request.query_params.get('export_format')
        or request.query_params.get('file_format')
        or 'csv'
    ).strip().lower()
    if fmt in ('csv',):
        return 'csv'
    if fmt in ('xlsx', 'excel'):
        return 'xlsx'
    raise ValidationError({'export_format': "Unsupported export format. Use 'csv' or 'xlsx'."})


def _build_csv_response(filename, headers, rows):
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)
    return response


def _build_xlsx_response(filename, sheet_title, headers, rows):
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = sheet_title
    sheet.append(headers)

    bold_font = Font(bold=True)
    for col_idx in range(1, len(headers) + 1):
        sheet.cell(row=1, column=col_idx).font = bold_font

    for row in rows:
        sheet.append(list(row))

    for col in sheet.columns:
        max_len = max((len(str(cell.value or '')) for cell in col), default=10)
        col_letter = col[0].column_letter
        sheet.column_dimensions[col_letter].width = min(max_len + 4, 45)

    buffer = BytesIO()
    workbook.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response


class EmployeeReportView(generics.ListAPIView):
    """Paginated Employee Directory & Joining-Date report for HR and Admin."""

    permission_classes = [IsAdminOrHR]
    serializer_class = EmployeeDirectoryReportSerializer

    @extend_schema(
        tags=['Reports'],
        summary='Employee directory and joining-date report',
        parameters=[
            OpenApiParameter(name='department', type=int, required=False),
            OpenApiParameter(name='employment_status', type=str, required=False),
            OpenApiParameter(name='joining_date_from', type=str, required=False),
            OpenApiParameter(name='joining_date_to', type=str, required=False),
            OpenApiParameter(name='search', type=str, required=False),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Employee.objects.none()
        return _filter_employees_queryset(self.request)


class DepartmentReportView(generics.ListAPIView):
    """Paginated Department-wise employee report using ORM aggregation."""

    permission_classes = [IsAdminOrHR]
    serializer_class = DepartmentReportSerializer

    @extend_schema(
        tags=['Reports'],
        summary='Department-wise employee report',
        parameters=[
            OpenApiParameter(name='department', type=int, required=False),
            OpenApiParameter(name='search', type=str, required=False),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = Department.objects.annotate(
            total_employees=Count('employees'),
            active_employees=Count(
                'employees', filter=Q(employees__employment_status=Employee.EmploymentStatus.ACTIVE)
            ),
            inactive_employees=Count(
                'employees', filter=Q(employees__employment_status=Employee.EmploymentStatus.INACTIVE)
            ),
            on_leave_employees=Count(
                'employees', filter=Q(employees__employment_status=Employee.EmploymentStatus.ON_LEAVE)
            ),
        ).order_by('name')

        dept_id = _parse_int_param(self.request, 'department')
        if dept_id is not None:
            qs = qs.filter(id=dept_id)

        search = self.request.query_params.get('search')
        if search:
            qs = qs.filter(name__icontains=search)

        return qs


class AttendanceReportView(generics.ListAPIView):
    """Paginated Attendance report with date range, department, and status filters."""

    permission_classes = [IsAdminOrHR]
    serializer_class = AttendanceReportSerializer

    @extend_schema(
        tags=['Reports'],
        summary='Attendance report',
        parameters=[
            OpenApiParameter(name='date_from', type=str, required=False),
            OpenApiParameter(name='date_to', type=str, required=False),
            OpenApiParameter(name='department', type=int, required=False),
            OpenApiParameter(name='employment_status', type=str, required=False),
            OpenApiParameter(name='status', type=str, required=False),
            OpenApiParameter(name='employee', type=int, required=False),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Attendance.objects.none()
        return _filter_attendance_queryset(self.request)


class MonthlyAttendanceReportView(APIView):
    """Paginated monthly aggregated attendance report across employees."""

    permission_classes = [IsAdminOrHR]
    serializer_class = MonthlyAttendanceReportRowSerializer

    @extend_schema(
        tags=['Reports'],
        summary='Monthly attendance report',
        parameters=[
            OpenApiParameter(name='year', type=int, required=False),
            OpenApiParameter(name='month', type=int, required=False),
            OpenApiParameter(name='department', type=int, required=False),
            OpenApiParameter(name='employment_status', type=str, required=False),
        ],
        responses={200: MonthlyAttendanceReportRowSerializer(many=True)},
    )
    def get(self, request):
        today = timezone.localdate()
        try:
            year = int(request.query_params.get('year', today.year))
            month = int(request.query_params.get('month', today.month))
        except (TypeError, ValueError) as exc:
            raise ValidationError({'detail': 'Year and month must be valid integers.'}) from exc

        if not (1 <= month <= 12):
            raise ValidationError({'month': 'Month must be between 1 and 12.'})

        qs = Attendance.objects.filter(attendance_date__year=year, attendance_date__month=month)
        dept_id = _parse_int_param(request, 'department')
        if dept_id is not None:
            qs = qs.filter(employee__department_id=dept_id)

        emp_status = request.query_params.get('employment_status')
        if emp_status:
            qs = qs.filter(employee__employment_status=emp_status)

        rows = (
            qs.values(
                'employee_id',
                'employee__employee_id',
                'employee__first_name',
                'employee__last_name',
                'employee__department__name',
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

        data = [
            {
                'employee_id': r['employee_id'],
                'employee_code': r['employee__employee_id'],
                'employee_name': f"{r['employee__first_name']} {r['employee__last_name']}".strip(),
                'department_name': r['employee__department__name'],
                'year': year,
                'month': month,
                'total_working_days': r['total_working_days'],
                'present_days': r['present_days'],
                'absent_days': r['absent_days'],
                'half_days': r['half_days'],
                'leave_days': r['leave_days'],
                'total_working_hours': r['total_working_hours'],
            }
            for r in rows
        ]

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(data, request)
        if page is not None:
            return paginator.get_paginated_response(page)
        return Response(data)


class LeaveReportView(generics.ListAPIView):
    """Paginated Leave application report with date range, department, and status filters."""

    permission_classes = [IsAdminOrHR]
    serializer_class = LeaveReportSerializer

    @extend_schema(
        tags=['Reports'],
        summary='Leave application report',
        parameters=[
            OpenApiParameter(name='date_from', type=str, required=False),
            OpenApiParameter(name='date_to', type=str, required=False),
            OpenApiParameter(name='department', type=int, required=False),
            OpenApiParameter(name='employment_status', type=str, required=False),
            OpenApiParameter(name='leave_type', type=str, required=False),
            OpenApiParameter(name='status', type=str, required=False),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Leave.objects.none()
        qs = Leave.objects.select_related('employee', 'employee__department', 'reviewed_by').order_by('-applied_at')

        date_from, date_to = _parse_date_range(self.request, 'date_from', 'date_to')
        if date_from:
            qs = qs.filter(end_date__gte=date_from)
        if date_to:
            qs = qs.filter(start_date__lte=date_to)

        dept_id = _parse_int_param(self.request, 'department')
        if dept_id is not None:
            qs = qs.filter(employee__department_id=dept_id)

        emp_status = self.request.query_params.get('employment_status')
        if emp_status:
            qs = qs.filter(employee__employment_status=emp_status)

        leave_type = self.request.query_params.get('leave_type')
        if leave_type:
            qs = qs.filter(leave_type=leave_type)

        leave_status = self.request.query_params.get('status')
        if leave_status:
            qs = qs.filter(status=leave_status)

        return qs


class EmployeeExportView(APIView):
    """Export filtered non-sensitive Employee Directory records as CSV or Excel (.xlsx)."""

    permission_classes = [IsAdminOrHR]

    @extend_schema(
        tags=['Reports'],
        summary='Export employees report (CSV / Excel)',
        parameters=[
            OpenApiParameter(name='export_format', description='csv or xlsx (default: csv)', type=str, required=False),
            OpenApiParameter(name='department', type=int, required=False),
            OpenApiParameter(name='employment_status', type=str, required=False),
            OpenApiParameter(name='joining_date_from', type=str, required=False),
            OpenApiParameter(name='joining_date_to', type=str, required=False),
        ],
        responses={200: OpenApiTypes.BINARY},
    )
    def get(self, request):
        fmt = _get_export_format(request)
        employees = _filter_employees_queryset(request)

        headers = [
            'Employee ID',
            'Full Name',
            'Email',
            'Phone Number',
            'Job Title',
            'Department',
            'Date of Joining',
            'Employment Status',
        ]
        rows = [
            [
                emp.employee_id,
                emp.full_name,
                emp.email,
                emp.phone_number,
                emp.job_title,
                emp.department.name,
                emp.date_of_joining.isoformat(),
                emp.employment_status,
            ]
            for emp in employees
        ]

        today_str = timezone.localdate().isoformat()
        if fmt == 'xlsx':
            return _build_xlsx_response(f'employees_report_{today_str}.xlsx', 'Employees', headers, rows)
        return _build_csv_response(f'employees_report_{today_str}.csv', headers, rows)


class AttendanceExportView(APIView):
    """Export filtered Attendance records as CSV or Excel (.xlsx)."""

    permission_classes = [IsAdminOrHR]

    @extend_schema(
        tags=['Reports'],
        summary='Export attendance report (CSV / Excel)',
        parameters=[
            OpenApiParameter(name='export_format', description='csv or xlsx (default: csv)', type=str, required=False),
            OpenApiParameter(name='date_from', type=str, required=False),
            OpenApiParameter(name='date_to', type=str, required=False),
            OpenApiParameter(name='department', type=int, required=False),
            OpenApiParameter(name='employment_status', type=str, required=False),
            OpenApiParameter(name='status', type=str, required=False),
        ],
        responses={200: OpenApiTypes.BINARY},
    )
    def get(self, request):
        fmt = _get_export_format(request)
        records = _filter_attendance_queryset(request)

        headers = [
            'Employee ID',
            'Employee Name',
            'Department',
            'Attendance Date',
            'Check In',
            'Check Out',
            'Status',
            'Total Working Hours',
            'Remarks',
        ]
        rows = [
            [
                rec.employee.employee_id,
                rec.employee.full_name,
                rec.employee.department.name,
                rec.attendance_date.isoformat(),
                rec.check_in.strftime('%H:%M:%S') if rec.check_in else '',
                rec.check_out.strftime('%H:%M:%S') if rec.check_out else '',
                rec.status,
                str(rec.total_working_hours),
                rec.remarks,
            ]
            for rec in records
        ]

        today_str = timezone.localdate().isoformat()
        if fmt == 'xlsx':
            return _build_xlsx_response(f'attendance_report_{today_str}.xlsx', 'Attendance', headers, rows)
        return _build_csv_response(f'attendance_report_{today_str}.csv', headers, rows)
