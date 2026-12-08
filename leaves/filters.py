import django_filters

from .models import Leave


class LeaveFilter(django_filters.FilterSet):
    """FilterSet for querying leave applications by employee, type, status, and date bounds."""

    employee = django_filters.NumberFilter(field_name='employee_id')
    leave_type = django_filters.ChoiceFilter(choices=Leave.LeaveType.choices)
    status = django_filters.ChoiceFilter(choices=Leave.Status.choices)
    start_date_from = django_filters.DateFilter(field_name='start_date', lookup_expr='gte')
    end_date_to = django_filters.DateFilter(field_name='end_date', lookup_expr='lte')

    class Meta:
        model = Leave
        fields = ('employee', 'leave_type', 'status', 'start_date_from', 'end_date_to')
