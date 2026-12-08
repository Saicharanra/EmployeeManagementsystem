from django.db.models import Count, Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from employees.permissions import IsAdminOrHR, IsAdminOrLeaveOwner, is_admin_or_hr
from .filters import LeaveFilter
from .models import Leave
from .serializers import LeaveReviewActionSerializer, LeaveSerializer, LeaveSummarySerializer


@extend_schema_view(
    list=extend_schema(
        tags=['Leaves'],
        summary='List leave applications',
        description='HR/Admin view all leave applications; Employees view only their own.',
        parameters=[
            OpenApiParameter(name='employee', description='Filter by employee ID', required=False, type=int),
            OpenApiParameter(name='leave_type', description='Filter by leave type (Casual, Sick, Earned, Unpaid)', required=False, type=str),
            OpenApiParameter(name='status', description='Filter by status (Pending, Approved, Rejected, Cancelled)', required=False, type=str),
        ],
    ),
    create=extend_schema(
        tags=['Leaves'],
        summary='Apply for leave',
        description='Submit a Casual, Sick, Earned, or Unpaid leave application. Prevents invalid dates and overlaps.',
    ),
    retrieve=extend_schema(
        tags=['Leaves'],
        summary='Retrieve a leave application',
        description='Retrieve details of a specific leave application (HR/Admin or applicant owner).',
    ),
    partial_update=extend_schema(
        tags=['Leaves'],
        summary='Review a leave application (HR/Admin)',
        description='HR or Admin approves or rejects a Pending leave application and records review audit metadata.',
    ),
    update=extend_schema(
        tags=['Leaves'],
        summary='Replace a leave application (HR/Admin)',
        description='Update a Pending leave application. Requires HR or Admin privileges.',
    ),
    destroy=extend_schema(
        tags=['Leaves'],
        summary='Delete a leave application (HR/Admin)',
        description='Delete a leave application. Requires HR or Admin privileges.',
    ),
)
class LeaveViewSet(viewsets.ModelViewSet):
    """REST API endpoints for applying, listing, reviewing, cancelling, and summarizing leaves."""

    serializer_class = LeaveSerializer
    permission_classes = [IsAdminOrLeaveOwner]
    filterset_class = LeaveFilter
    search_fields = ('employee__employee_id', 'employee__first_name', 'employee__last_name', 'reason')
    ordering_fields = ('id', 'start_date', 'end_date', 'status', 'applied_at', 'reviewed_at')

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Leave.objects.none()
        base_qs = Leave.objects.select_related('employee', 'employee__department', 'reviewed_by').all()
        if self.action == 'list' and not is_admin_or_hr(self.request.user):
            return base_qs.filter(employee__user=self.request.user)
        return base_qs

    def perform_create(self, serializer):
        employee = serializer.validated_data['employee']
        if not is_admin_or_hr(self.request.user) and employee.user_id != self.request.user.id:
            raise PermissionDenied('Employees can apply for leave only for themselves.')
        serializer.save(status=Leave.Status.PENDING, reviewed_by=None, reviewed_at=None)

    def _assert_not_self_review(self, leave, user):
        if leave.employee.user_id == user.id:
            raise PermissionDenied('Users cannot approve or reject their own leave application.')

    def perform_update(self, serializer):
        instance = serializer.instance
        new_status = serializer.validated_data.get('status')
        if new_status in (Leave.Status.APPROVED, Leave.Status.REJECTED):
            if not is_admin_or_hr(self.request.user):
                raise PermissionDenied('Only HR or Admin can approve or reject leave applications.')
            self._assert_not_self_review(instance, self.request.user)
            serializer.save(reviewed_by=self.request.user, reviewed_at=timezone.now())
        else:
            serializer.save()

    def _review_leave(self, request, target_status):
        leave = self.get_object()
        if leave.status != Leave.Status.PENDING:
            raise ValidationError({'status': f'Cannot review a leave application that is already {leave.status}.'})
        self._assert_not_self_review(leave, request.user)

        action_serializer = LeaveReviewActionSerializer(data=request.data)
        action_serializer.is_valid(raise_exception=True)

        leave.status = target_status
        leave.reviewed_by = request.user
        leave.reviewed_at = timezone.now()
        if 'review_comment' in action_serializer.validated_data:
            leave.review_comment = action_serializer.validated_data['review_comment']
        leave.save(update_fields=['status', 'reviewed_by', 'review_comment', 'reviewed_at', 'updated_at'])
        return Response(self.get_serializer(leave).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=['Leaves'],
        summary='Approve a pending leave application (HR/Admin)',
        request=LeaveReviewActionSerializer,
    )
    @action(detail=True, methods=['post'], url_path='approve', permission_classes=[IsAdminOrHR])
    def approve(self, request, pk=None):
        return self._review_leave(request, Leave.Status.APPROVED)

    @extend_schema(
        tags=['Leaves'],
        summary='Reject a pending leave application (HR/Admin)',
        request=LeaveReviewActionSerializer,
    )
    @action(detail=True, methods=['post'], url_path='reject', permission_classes=[IsAdminOrHR])
    def reject(self, request, pk=None):
        return self._review_leave(request, Leave.Status.REJECTED)

    @extend_schema(
        tags=['Leaves'],
        summary='Cancel an eligible pending leave application',
        description='Allows the applicant employee (or HR/Admin) to cancel a Pending leave application.',
        request=None,
        responses={200: LeaveSerializer},
    )
    @action(detail=True, methods=['post'], url_path='cancel')
    def cancel(self, request, pk=None):
        leave = self.get_object()
        if leave.status != Leave.Status.PENDING:
            raise ValidationError(
                {'status': f'Only Pending leave applications can be cancelled (current status: {leave.status}).'}
            )
        leave.status = Leave.Status.CANCELLED
        leave.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer(leave).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=['Leaves'],
        summary='View own leave applications',
        description='Returns paginated leave applications belonging to the currently authenticated employee.',
    )
    @action(detail=False, methods=['get'], url_path='my-leaves', permission_classes=[permissions.IsAuthenticated])
    def my_leaves(self, request):
        employee = getattr(request.user, 'employee_profile', None)
        if not employee:
            raise ValidationError({'detail': 'No employee profile is linked to this user account.'})
        queryset = self.filter_queryset(
            Leave.objects.select_related('employee', 'reviewed_by').filter(employee=employee)
        )
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @extend_schema(
        tags=['Leaves'],
        summary='Get authorized leave summary',
        description='Returns leave counts by status and type plus total approved days. HR/Admin see all (or filter by employee); Employees see only own.',
        parameters=[
            OpenApiParameter(name='employee', description='Optional employee ID (HR/Admin only)', required=False, type=int),
        ],
        responses={200: LeaveSummarySerializer},
    )
    @action(detail=False, methods=['get'], url_path='summary', permission_classes=[permissions.IsAuthenticated])
    def summary(self, request):
        qs = Leave.objects.all()
        employee_param = request.query_params.get('employee')

        if is_admin_or_hr(request.user):
            if employee_param:
                try:
                    qs = qs.filter(employee_id=int(employee_param))
                except ValueError as exc:
                    raise ValidationError({'employee': 'Employee ID must be an integer.'}) from exc
        else:
            own_employee = getattr(request.user, 'employee_profile', None)
            if not own_employee:
                raise ValidationError({'detail': 'No employee profile is linked to this user account.'})
            if employee_param and str(employee_param) != str(own_employee.id):
                raise PermissionDenied('You do not have permission to view another employee leave summary.')
            qs = qs.filter(employee=own_employee)

        counts = qs.aggregate(
            total_applications=Count('id'),
            pending=Count('id', filter=Q(status=Leave.Status.PENDING)),
            approved=Count('id', filter=Q(status=Leave.Status.APPROVED)),
            rejected=Count('id', filter=Q(status=Leave.Status.REJECTED)),
            cancelled=Count('id', filter=Q(status=Leave.Status.CANCELLED)),
            casual=Count('id', filter=Q(leave_type=Leave.LeaveType.CASUAL)),
            sick=Count('id', filter=Q(leave_type=Leave.LeaveType.SICK)),
            earned=Count('id', filter=Q(leave_type=Leave.LeaveType.EARNED)),
            unpaid=Count('id', filter=Q(leave_type=Leave.LeaveType.UNPAID)),
        )
        approved_leaves = qs.filter(status=Leave.Status.APPROVED).only('start_date', 'end_date')
        total_approved_days = sum(item.duration_days for item in approved_leaves)

        return Response(
            {
                **counts,
                'total_approved_days': total_approved_days,
            },
            status=status.HTTP_200_OK,
        )


# Backward-compatible alias
LeaveRequestViewSet = LeaveViewSet
