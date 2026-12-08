import django_filters

from .models import Attendance


class AttendanceFilter(django_filters.FilterSet):
    """FilterSet for filtering attendance records by employee, date, date range, and status."""

    employee = django_filters.NumberFilter(field_name='employee_id')
    attendance_date = django_filters.DateFilter(field_name='attendance_date')
    date = django_filters.DateFilter(field_name='attendance_date')
    date_from = django_filters.DateFilter(field_name='attendance_date', lookup_expr='gte')
    date_to = django_filters.DateFilter(field_name='attendance_date', lookup_expr='lte')
    status = django_filters.ChoiceFilter(choices=Attendance.Status.choices)

    class Meta:
        model = Attendance
        fields = ('employee', 'attendance_date', 'date', 'date_from', 'date_to', 'status')
