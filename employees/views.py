from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from .filters import EmployeeFilter
from .models import Employee, EmployeeProfile
from .permissions import IsOwnerOrAdminHR, is_admin_or_hr
from .serializers import EmployeeProfileSerializer, EmployeeSerializer

PERMITTED_SELF_UPDATE_FIELDS = {'phone_number'}


@extend_schema_view(
    list=extend_schema(
        tags=['Employees'],
        summary='List employees',
        description=(
            'Administrators receive a paginated list of all employees with search and filtering. '
            'Regular employees receive only their own employee record.'
        ),
        parameters=[
            OpenApiParameter(name='search', description='Search by employee_id, first name, last name, email, or job title', required=False, type=str),
            OpenApiParameter(name='department', description='Filter by department ID', required=False, type=int),
            OpenApiParameter(name='employment_status', description='Filter by employment status (Active, Inactive, On Leave)', required=False, type=str),
            OpenApiParameter(name='job_title', description='Filter by job title (case-insensitive contains)', required=False, type=str),
        ],
    ),
    create=extend_schema(
        tags=['Employees'],
        summary='Create an employee',
        description='Create a new employee record. Requires administrator privileges.',
    ),
    retrieve=extend_schema(
        tags=['Employees'],
        summary='Retrieve an employee',
        description='Retrieve details of a specific employee. Regular employees can view only their own profile.',
    ),
    update=extend_schema(
        tags=['Employees'],
        summary='Update an employee',
        description='Full update of an employee record (admin) or permitted personal fields (self).',
    ),
    partial_update=extend_schema(
        tags=['Employees'],
        summary='Partially update an employee',
        description='Partial update of an employee record (admin) or permitted personal fields (phone_number) for self.',
    ),
    destroy=extend_schema(
        tags=['Employees'],
        summary='Delete an employee',
        description='Delete an employee record. Requires administrator privileges.',
    ),
)
class EmployeeViewSet(viewsets.ModelViewSet):
    """REST API endpoints for managing Employee records with role-based access control."""

    serializer_class = EmployeeSerializer
    permission_classes = [IsOwnerOrAdminHR]
    filterset_class = EmployeeFilter
    search_fields = ('employee_id', 'first_name', 'last_name', 'email', 'job_title')
    ordering_fields = (
        'id',
        'employee_id',
        'first_name',
        'last_name',
        'email',
        'job_title',
        'date_of_joining',
        'salary',
        'created_at',
    )

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Employee.objects.none()
        base_qs = Employee.objects.select_related('department', 'user', 'profile').all()
        if self.action == 'list' and not is_admin_or_hr(self.request.user):
            return base_qs.filter(user=self.request.user)
        return base_qs

    def _validate_self_update_fields(self, request, instance):
        if is_admin_or_hr(request.user):
            return
        disallowed = []
        for key, incoming_val in request.data.items():
            if key in PERMITTED_SELF_UPDATE_FIELDS:
                continue
            current_val = getattr(instance, key, None)
            if hasattr(current_val, 'pk'):
                current_val = current_val.pk
            if str(current_val) != str(incoming_val):
                disallowed.append(key)
        if disallowed:
            raise PermissionDenied(
                f'Employees can only update {", ".join(sorted(PERMITTED_SELF_UPDATE_FIELDS))}. '
                f'Restricted fields: {", ".join(sorted(disallowed))}.'
            )

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        self._validate_self_update_fields(request, instance)
        return super().update(request, *args, **kwargs)

    @extend_schema(
        tags=['Employees'],
        summary='Get or update current user employee record',
        description='Allows an authenticated employee to view or update their own permitted personal details.',
    )
    @action(detail=False, methods=['get', 'patch'], url_path='me', permission_classes=[permissions.IsAuthenticated])
    def me(self, request):
        employee = Employee.objects.select_related('department', 'user', 'profile').filter(user=request.user).first()
        if not employee:
            return Response(
                {'detail': 'No employee profile is linked to this user account.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        if request.method == 'GET':
            return Response(self.get_serializer(employee).data)
        self._validate_self_update_fields(request, employee)
        serializer = self.get_serializer(employee, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    @extend_schema(
        tags=['Employees'],
        summary='Get, create, or update an employee profile',
        description='Manage the one-to-one EmployeeProfile (address, date_of_birth, emergency_contact, profile_picture).',
        request=EmployeeProfileSerializer,
        responses={200: EmployeeProfileSerializer, 201: EmployeeProfileSerializer},
    )
    @action(detail=True, methods=['get', 'post', 'patch'], url_path='profile')
    def profile(self, request, pk=None):
        employee = self.get_object()
        profile_obj = EmployeeProfile.objects.filter(employee=employee).first()

        if request.method == 'GET':
            if not profile_obj:
                return Response({'detail': 'Profile not found for this employee.'}, status=status.HTTP_404_NOT_FOUND)
            return Response(EmployeeProfileSerializer(profile_obj).data)

        if request.method == 'POST':
            if profile_obj:
                return Response({'detail': 'Profile already exists for this employee.'}, status=status.HTTP_400_BAD_REQUEST)
            serializer = EmployeeProfileSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            serializer.save(employee=employee)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        if not profile_obj:
            return Response({'detail': 'Profile not found for this employee.'}, status=status.HTTP_404_NOT_FOUND)
        serializer = EmployeeProfileSerializer(profile_obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)
