from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken, TokenError

from .models import Employee
from .permissions import ROLE_ADMIN, ROLE_EMPLOYEE, ROLE_HR, get_user_role

User = get_user_model()

ROLE_TO_GROUP = {
    'admin': ROLE_ADMIN,
    'hr': ROLE_HR,
    'employee': ROLE_EMPLOYEE,
}


def assign_user_role_group(user, role_key):
    """Assign exactly one canonical role group (Admin, HR, or Employee) to a user."""
    target_group_name = ROLE_TO_GROUP[role_key]
    for group_name in ROLE_TO_GROUP.values():
        group, _ = Group.objects.get_or_create(name=group_name)
        if group_name == target_group_name:
            user.groups.add(group)
        else:
            user.groups.remove(group)
    if role_key == 'admin':
        if not user.is_staff:
            user.is_staff = True
            user.save(update_fields=['is_staff'])
    else:
        if user.is_staff or user.is_superuser:
            user.is_staff = False
            user.is_superuser = False
            user.save(update_fields=['is_staff', 'is_superuser'])


def serialize_user_summary(user):
    """Build a consistent public representation of the authenticated user."""
    employee = getattr(user, 'employee_profile', None)
    return {
        'id': user.id,
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'role': get_user_role(user),
        'employee_id': employee.id if employee else None,
    }


class UserRegistrationSerializer(serializers.ModelSerializer):
    """Validates user registration, hashes password, assigns Employee group, and links matching Employee."""

    password = serializers.CharField(write_only=True, min_length=8, style={'input_type': 'password'})
    password_confirm = serializers.CharField(
        write_only=True, required=False, style={'input_type': 'password'}
    )
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'password', 'password_confirm')
        read_only_fields = ('id',)

    def validate_username(self, value):
        cleaned = value.strip()
        if User.objects.filter(username__iexact=cleaned).exists():
            raise serializers.ValidationError('A user with this username already exists.')
        return cleaned

    def validate_email(self, value):
        cleaned = value.strip().lower()
        if User.objects.filter(email__iexact=cleaned).exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return cleaned

    def validate(self, attrs):
        password = attrs.get('password')
        password_confirm = attrs.pop('password_confirm', None)
        if password_confirm is not None and password != password_confirm:
            raise serializers.ValidationError({'password_confirm': 'Passwords do not match.'})

        validate_password(password)
        return attrs

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', '').strip(),
            last_name=validated_data.get('last_name', '').strip(),
            is_staff=False,
            is_superuser=False,
        )
        assign_user_role_group(user, 'employee')

        # Auto-link to an existing unlinked Employee with the same email if present.
        employee = Employee.objects.filter(email__iexact=user.email, user__isnull=True).first()
        if employee:
            employee.user = user
            employee.save(update_fields=['user', 'updated_at'])
        return user


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """Extends SimpleJWT login response with user role and linked employee metadata."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token['username'] = user.username
        token['role'] = get_user_role(user)
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data['user'] = serialize_user_summary(self.user)
        return data


class UserSummarySerializer(serializers.Serializer):
    """Schema serializer representing an authenticated user's profile summary."""

    id = serializers.IntegerField()
    username = serializers.CharField()
    email = serializers.EmailField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    role = serializers.ChoiceField(choices=['admin', 'hr', 'employee'])
    employee_id = serializers.IntegerField(allow_null=True)


class ChangePasswordSerializer(serializers.Serializer):
    """Validates current password and updates to a strong new hashed password."""

    old_password = serializers.CharField(write_only=True, required=True, style={'input_type': 'password'})
    new_password = serializers.CharField(
        write_only=True, required=True, min_length=8, style={'input_type': 'password'}
    )
    new_password_confirm = serializers.CharField(
        write_only=True, required=False, style={'input_type': 'password'}
    )

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value

    def validate(self, attrs):
        new_password = attrs['new_password']
        confirm = attrs.pop('new_password_confirm', None)
        if confirm is not None and new_password != confirm:
            raise serializers.ValidationError({'new_password_confirm': 'New passwords do not match.'})
        if attrs['old_password'] == new_password:
            raise serializers.ValidationError({'new_password': 'New password must differ from current password.'})
        validate_password(new_password, user=self.context['request'].user)
        return attrs

    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.save(update_fields=['password'])
        return user


class UserManagementSerializer(serializers.ModelSerializer):
    """Admin-only serializer for creating, updating, and assigning roles to user accounts."""

    password = serializers.CharField(
        write_only=True, required=False, min_length=8, style={'input_type': 'password'}
    )
    role = serializers.ChoiceField(choices=['admin', 'hr', 'employee'], default='employee')

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name', 'is_active', 'role', 'password')
        read_only_fields = ('id',)

    def validate_email(self, value):
        cleaned = value.strip().lower()
        qs = User.objects.filter(email__iexact=cleaned)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError('A user with this email already exists.')
        return cleaned

    def validate(self, attrs):
        if self.instance is None and not attrs.get('password'):
            raise serializers.ValidationError({'password': 'Password is required when creating a user.'})
        if attrs.get('password'):
            validate_password(attrs['password'])
        return attrs

    def create(self, validated_data):
        role = validated_data.pop('role', 'employee')
        password = validated_data.pop('password')
        user = User.objects.create_user(password=password, **validated_data)
        assign_user_role_group(user, role)
        return user

    def update(self, instance, validated_data):
        role = validated_data.pop('role', None)
        password = validated_data.pop('password', None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        if role:
            assign_user_role_group(instance, role)
        return instance

    def to_representation(self, instance):
        return {
            'id': instance.id,
            'username': instance.username,
            'email': instance.email,
            'first_name': instance.first_name,
            'last_name': instance.last_name,
            'is_active': instance.is_active,
            'role': get_user_role(instance),
        }


class LogoutSerializer(serializers.Serializer):
    """Validates and blacklists a refresh token on logout."""

    refresh = serializers.CharField(required=True)

    def validate(self, attrs):
        self.token = attrs['refresh']
        return attrs

    def save(self, **kwargs):
        try:
            RefreshToken(self.token).blacklist()
        except TokenError as exc:
            raise serializers.ValidationError({'refresh': 'Invalid or expired refresh token.'}) from exc
