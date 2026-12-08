from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from employees.models import Employee
from employees.permissions import IsAdminOrHR, IsAdminOrReadOnly
from employees.serializers import EmployeeSerializer
from .models import Department
from .serializers import (
    AssignEmployeeSerializer,
    DepartmentDetailSerializer,
    DepartmentEmployeeSerializer,
    DepartmentSerializer,
    DepartmentStatisticsSerializer,
)


@extend_schema_view(
    list=extend_schema(
        tags=['Departments'],
        summary='List departments',
        description='Returns a paginated list of departments with employee counts. Supports searching by name.',
        parameters=[
            OpenApiParameter(name='search', description='Search departments by name or description', required=False, type=str),
        ],
    ),
    create=extend_schema(
        tags=['Departments'],
        summary='Create a department',
        description='Create a new department. Requires administrator privileges.',
    ),
    retrieve=extend_schema(
        tags=['Departments'],
        summary='Retrieve a department',
        description='Returns department details along with non-sensitive summaries of assigned employees.',
    ),
    update=extend_schema(
        tags=['Departments'],
        summary='Update a department',
        description='Fully update department details. Requires administrator privileges.',
    ),
    partial_update=extend_schema(
        tags=['Departments'],
        summary='Partially update a department',
        description='Partially update department details. Requires administrator privileges.',
    ),
    destroy=extend_schema(
        tags=['Departments'],
        summary='Delete a department',
        description='Delete a department only when no employees are assigned to it. Requires administrator privileges.',
    ),
)
class DepartmentViewSet(viewsets.ModelViewSet):
    """REST API endpoints for managing organizational departments."""

    permission_classes = [IsAdminOrReadOnly]
    search_fields = ('name', 'description')
    ordering_fields = ('id', 'name', 'created_at', 'updated_at', 'employee_count')

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Department.objects.none()
        qs = Department.objects.annotate(employee_count=Count('employees')).order_by('name')
        if self.action == 'retrieve':
            qs = qs.prefetch_related('employees')
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return DepartmentDetailSerializer
        if self.action == 'employees':
            return DepartmentEmployeeSerializer
        if self.action == 'statistics':
            return DepartmentStatisticsSerializer
        if self.action == 'assign_employee':
            return AssignEmployeeSerializer
        return DepartmentSerializer

    def destroy(self, request, *args, **kwargs):
        department = self.get_object()
        if department.employees.exists():
            return Response(
                {'detail': 'Cannot delete department with assigned employees. Reassign employees first.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            self.perform_destroy(department)
        except ProtectedError:
            return Response(
                {'detail': 'Cannot delete department with assigned employees.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=['Departments'],
        summary='List employees in a department',
        description='Returns paginated employees assigned to this department (employee_id, full_name, email, job_title, employment_status).',
        responses={200: DepartmentEmployeeSerializer(many=True)},
    )
    @action(detail=True, methods=['get'], url_path='employees')
    def employees(self, request, pk=None):
        department = self.get_object()
        queryset = (
            department.employees.select_related('department')
            .only('id', 'employee_id', 'first_name', 'last_name', 'email', 'job_title', 'employment_status', 'department_id')
            .order_by('employee_id', 'last_name', 'first_name')
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = DepartmentEmployeeSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = DepartmentEmployeeSerializer(queryset, many=True)
        return Response(serializer.data)

    @extend_schema(
        tags=['Departments'],
        summary='Get department employee statistics',
        description='Returns total, Active, Inactive, and On Leave employee counts for the department using ORM aggregation.',
        responses={200: DepartmentStatisticsSerializer},
    )
    @action(detail=True, methods=['get'], url_path='statistics')
    def statistics(self, request, pk=None):
        department = self.get_object()
        stats = department.employees.aggregate(
            total_employees=Count('id'),
            active_employees=Count('id', filter=Q(employment_status=Employee.EmploymentStatus.ACTIVE)),
            inactive_employees=Count('id', filter=Q(employment_status=Employee.EmploymentStatus.INACTIVE)),
            on_leave_employees=Count('id', filter=Q(employment_status=Employee.EmploymentStatus.ON_LEAVE)),
        )
        payload = {
            'id': department.id,
            'department_name': department.name,
            'total_employees': stats['total_employees'],
            'active_employees': stats['active_employees'],
            'inactive_employees': stats['inactive_employees'],
            'on_leave_employees': stats['on_leave_employees'],
        }
        return Response(payload, status=status.HTTP_200_OK)

    @extend_schema(
        tags=['Departments'],
        summary='Assign an employee to a department',
        description='Assigns an existing employee to this department. Requires administrator privileges.',
        request=AssignEmployeeSerializer,
    )
    @action(
        detail=True,
        methods=['post'],
        url_path='assign-employee',
        permission_classes=[IsAdminOrHR],
    )
    def assign_employee(self, request, pk=None):
        department = self.get_object()
        serializer = AssignEmployeeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        employee = serializer.validated_data['employee']
        employee.department = department
        employee.save(update_fields=['department', 'updated_at'])
        return Response(
            {
                'detail': f'Employee {employee.full_name} assigned to {department.name}.',
                'employee': EmployeeSerializer(employee).data,
            },
            status=status.HTTP_200_OK,
        )
