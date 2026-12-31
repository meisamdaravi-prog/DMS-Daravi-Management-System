import re

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from .managers import UserManager


mobile_validator = RegexValidator(
    regex=r"^\+[1-9][0-9]{7,14}$",
    message="Enter a mobile number in canonical E.164 format, for example +989121234567.",
)


class User(AbstractBaseUser, PermissionsMixin):
    """Person-level identity; company and branch access live in memberships."""

    USERNAME_PATTERN = re.compile(r"^[a-z0-9_.@+-]{1,150}$")

    username = models.CharField(
        max_length=150,
        unique=True,
        db_index=True,
        validators=[RegexValidator(regex=r"^[a-zA-Z0-9_.@+-]{1,150}$", message="Use ASCII letters, digits, and . _ @ + - only.")],
    )
    first_name = models.CharField(max_length=150, blank=True)
    last_name = models.CharField(max_length=150, blank=True)
    mobile = models.CharField(max_length=16, blank=True, validators=[mobile_validator])
    email = models.EmailField(blank=True)
    is_staff = models.BooleanField(
        default=False,
        help_text="Grants access to Django's technical admin only; not a business role.",
    )
    is_active = models.BooleanField(default=True)
    force_password_change = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        constraints = [
            models.UniqueConstraint(
                Lower("username"), name="identity_user_username_ci_unique"
            ),
            models.UniqueConstraint(
                fields=["mobile"],
                condition=~models.Q(mobile=""),
                name="identity_user_mobile_unique",
            ),
            models.CheckConstraint(
                condition=~models.Q(username=""),
                name="identity_user_username_not_blank",
            ),
        ]

    def __str__(self):
        full_name = self.get_full_name()
        return full_name or self.username

    def get_full_name(self):
        return " ".join(part for part in (self.first_name, self.last_name) if part).strip()

    def get_short_name(self):
        return self.first_name or self.username

    def clean(self):
        super().clean()
        if self.username:
            self.username = self.normalize_username(self.username.strip()).lower()
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email.strip())
        if self.mobile:
            self.mobile = self.mobile.strip()

    def save(self, *args, **kwargs):
        # Keep canonical identifiers even when a caller bypasses the manager.
        if self.username:
            self.username = self.__class__.objects._normalize_username(self.username)
        if self.email:
            self.email = self.__class__.objects.normalize_email(self.email.strip())
        if self.mobile:
            self.mobile = self.mobile.strip()
        return super().save(*args, **kwargs)


# Import access models after User is defined to keep the custom user model stable.
from .access_models import (  # noqa: E402,F401
    AuditEvent,
    BootstrapRecord,
    BranchMembership,
    BranchPermissionGrant,
    CompanyMembership,
    CompanyPermissionGrant,
    CompanySingleton,
    MembershipInvitation,
    Permission,
    PlatformDelegation,
    PlatformPermissionGrant,
    Role,
    RoleAssignment,
    RolePermission,
)
