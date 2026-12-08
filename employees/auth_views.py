from django.contrib.auth import get_user_model
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import generics, permissions, status, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .auth_serializers import (
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    LogoutSerializer,
    UserManagementSerializer,
    UserRegistrationSerializer,
    UserSummarySerializer,
    serialize_user_summary,
)
from .permissions import IsAdmin

User = get_user_model()


@extend_schema(
    tags=['Authentication'],
    summary='Register a new user account',
    description='Creates a new Employee-role user account with securely hashed password and returns JWT tokens.',
    examples=[
        OpenApiExample(
            'Register Request',
            value={
                'username': 'jdoe',
                'email': 'jdoe@example.com',
                'first_name': 'John',
                'last_name': 'Doe',
                'password': 'StrongPassword123!',
                'password_confirm': 'StrongPassword123!',
            },
            request_only=True,
        )
    ],
)
class RegisterView(generics.CreateAPIView):
    """Register a new user account and issue initial JWT tokens."""

    serializer_class = UserRegistrationSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                'message': 'User registered successfully.',
                'user': serialize_user_summary(user),
                'refresh': str(refresh),
                'access': str(refresh.access_token),
            },
            status=status.HTTP_201_CREATED,
        )


@extend_schema(
    tags=['Authentication'],
    summary='Login with username and password',
    description='Authenticates credentials and returns JWT access and refresh tokens along with user role metadata.',
)
class CustomTokenObtainPairView(TokenObtainPairView):
    """Authenticate a user and return access/refresh JWT tokens."""

    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [permissions.AllowAny]


@extend_schema(
    tags=['Authentication'],
    summary='Refresh JWT access token',
    description='Exchanges a valid refresh token for a new access token (and rotates refresh token).',
)
class CustomTokenRefreshView(TokenRefreshView):
    """Refresh an access token using a valid refresh token."""

    permission_classes = [permissions.AllowAny]


@extend_schema(
    tags=['Authentication'],
    summary='Logout and invalidate refresh token',
    description='Blacklists the supplied refresh token so it can no longer be used to obtain access tokens.',
    request=LogoutSerializer,
    responses={200: OpenApiTypes.OBJECT},
)
class LogoutView(generics.GenericAPIView):
    """Blacklist the provided refresh token to invalidate the session."""

    serializer_class = LogoutSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': 'Successfully logged out.'}, status=status.HTTP_200_OK)


@extend_schema(
    tags=['Authentication'],
    summary='Get current authenticated user',
    description='Returns profile metadata, role (admin, hr, or employee), and linked employee ID.',
    responses={200: UserSummarySerializer},
)
class CurrentUserView(APIView):
    """Return details of the currently authenticated user."""

    serializer_class = UserSummarySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(serialize_user_summary(request.user), status=status.HTTP_200_OK)


@extend_schema(
    tags=['Authentication'],
    summary='Change authenticated user password',
    description='Verifies the current password and updates it with a validated, hashed new password.',
    request=ChangePasswordSerializer,
    responses={200: OpenApiTypes.OBJECT},
)
class ChangePasswordView(generics.GenericAPIView):
    """Allow an authenticated user to change their own password."""

    serializer_class = ChangePasswordSerializer
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({'detail': 'Password changed successfully.'}, status=status.HTTP_200_OK)


@extend_schema_view(
    list=extend_schema(tags=['User Management'], summary='List user accounts (Admin only)'),
    create=extend_schema(tags=['User Management'], summary='Create user account with role (Admin only)'),
    retrieve=extend_schema(tags=['User Management'], summary='Retrieve user account (Admin only)'),
    update=extend_schema(tags=['User Management'], summary='Update user account and role (Admin only)'),
    partial_update=extend_schema(tags=['User Management'], summary='Partially update user account (Admin only)'),
    destroy=extend_schema(tags=['User Management'], summary='Delete user account (Admin only)'),
)
class UserManagementViewSet(viewsets.ModelViewSet):
    """Admin-only user and role management endpoints (blocked for HR and Employee roles)."""

    queryset = User.objects.prefetch_related('groups').order_by('id')
    serializer_class = UserManagementSerializer
    permission_classes = [IsAdmin]
    search_fields = ('username', 'email', 'first_name', 'last_name')
