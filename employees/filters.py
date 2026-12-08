import django_filters

from .models import Employee


class EmployeeFilter(django_filters.FilterSet):
    """FilterSet for querying employees by department, job title, and employment status."""

    department = django_filters.NumberFilter(field_name='department_id')
    department_name = django_filters.CharFilter(field_name='department__name', lookup_expr='icontains')
    job_title = django_filters.CharFilter(field_name='job_title', lookup_expr='icontains')
    employment_status = django_filters.ChoiceFilter(choices=Employee.EmploymentStatus.choices)

    class Meta:
        model = Employee
        fields = ('department', 'department_name', 'job_title', 'employment_status')
