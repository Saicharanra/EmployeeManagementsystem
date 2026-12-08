from rest_framework.permissions import BasePermission, SAFE_METHODS

ROLE_ADMIN = 'Admin'
ROLE_HR = 'HR'
ROLE_EMPLOYEE = 'Employee'
ROLE_GROUPS = (ROLE_ADMIN, ROLE_HR, ROLE_EMPLOYEE)


def is_admin_user(user):
    """Return True when the authenticated user is an Administrator."""
    return bool(
        user
        and user.is_authenticated
        and (user.is_superuser or user.is_staff or user.groups.filter(name=ROLE_ADMIN).exists())
    )


def is_hr_user(user):
    """Return True when the authenticated user belongs to the HR role."""
    return bool(
        user
        and user.is_authenticated
        and not is_admin_user(user)
        and user.groups.filter(name=ROLE_HR).exists()
    )


def is_admin_or_hr(user):
    """Return True when the authenticated user has either Admin or HR privileges."""
    return bool(
        user
        and user.is_authenticated
        and (
            user.is_superuser
            or user.is_staff
            or user.groups.filter(name__in=[ROLE_ADMIN, ROLE_HR]).exists()
        )
    )


def get_user_role(user):
    """Return the canonical lowercase role label ('admin', 'hr', or 'employee')."""
    if is_admin_user(user):
        return 'admin'
    if user and user.is_authenticated and user.groups.filter(name=ROLE_HR).exists():
        return 'hr'
    return 'employee'


def _is_record_owner(user, obj):
    """Check whether the authenticated user owns an Employee, Profile, Attendance, or Leave object."""
    if not (user and user.is_authenticated):
        return False
    if hasattr(obj, 'user_id'):
        return obj.user_id == user.id
    if hasattr(obj, 'employee') and hasattr(obj.employee, 'user_id'):
        return obj.employee.user_id == user.id
    return False


class IsAdmin(BasePermission):
    """Allow access only to authenticated Admin users."""

    message = 'Administrator privileges are required to perform this action.'

    def has_permission(self, request, view):
        return is_admin_user(request.user)


class IsHR(BasePermission):
    """Allow access only to authenticated HR users."""

    message = 'HR privileges are required to perform this action.'

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.groups.filter(name=ROLE_HR).exists()
        )


class IsAdminOrHR(BasePermission):
    """Allow access to authenticated Admin or HR users."""

    message = 'Administrator or HR privileges are required to perform this action.'

    def has_permission(self, request, view):
        return is_admin_or_hr(request.user)


class IsOwnerOrAdminHR(BasePermission):
    """
    Allow Admin or HR full access to records.
    Employees can access only their own records (and cannot create/delete employee records).
    """

    message = 'You do not have permission to access or modify another employee record.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if getattr(view, 'action', None) in ('create', 'destroy'):
            return is_admin_or_hr(request.user)
        return True

    def has_object_permission(self, request, view, obj):
        if is_admin_or_hr(request.user):
            return True
        if request.method == 'DELETE':
            return False
        return _is_record_owner(request.user, obj)


# Backward-compatible aliases used by existing modules
IsAdminUserOnly = IsAdmin


class IsAdminOrReadOnly(BasePermission):
    """Allow authenticated users to read, and Admin or HR users to write."""

    message = 'Administrator or HR privileges are required to modify this resource.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return is_admin_or_hr(request.user)


IsAdminOrSelfEmployee = IsOwnerOrAdminHR


class IsAdminOrAttendanceOwner(BasePermission):
    """
    Admin and HR users can view, create, and update any attendance record.
    Employees can only view or mark their own attendance, not modify existing records.
    """

    message = 'You do not have permission to access or modify this attendance record.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if getattr(view, 'action', None) in ('create', 'update', 'partial_update', 'destroy'):
            return is_admin_or_hr(request.user)
        return True

    def has_object_permission(self, request, view, obj):
        if is_admin_or_hr(request.user):
            return True
        if request.method in SAFE_METHODS or getattr(view, 'action', None) == 'cancel':
            return _is_record_owner(request.user, obj)
        return False


class IsAdminOrLeaveOwner(BasePermission):
    """
    Admin and HR users can view, approve, or reject any leave request.
    Employees can submit and view only their own leave requests.
    """

    message = 'You do not have permission to access or modify this leave request.'

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if getattr(view, 'action', None) in ('approve', 'reject', 'destroy'):
            return is_admin_or_hr(request.user)
        return True

    def has_object_permission(self, request, view, obj):
        if is_admin_or_hr(request.user):
            return True
        if request.method in SAFE_METHODS or getattr(view, 'action', None) == 'cancel':
            return _is_record_owner(request.user, obj)
        return False
