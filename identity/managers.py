from django.contrib.auth.base_user import BaseUserManager
from django.core.exceptions import ValidationError


class UserManager(BaseUserManager):
    """Create users with a canonical login identifier and safe privilege defaults."""

    use_in_migrations = True

    def _normalize_username(self, username):
        if not isinstance(username, str) or not username.strip():
            raise ValueError("A non-empty username is required.")
        # Usernames are deliberately case-insensitive and ASCII-only so that
        # application normalization and the database Lower() constraint agree.
        value = self.model.normalize_username(username.strip()).lower()
        if not self.model.USERNAME_PATTERN.fullmatch(value):
            raise ValidationError({"username": "Use ASCII letters, digits, and . _ @ + - only."})
        return value

    def get_by_natural_key(self, username):
        return self.get(**{self.model.USERNAME_FIELD: self._normalize_username(username)})

    def _create_user(self, username, password, **extra_fields):
        username = self._normalize_username(username)
        email = extra_fields.get("email")
        if email:
            extra_fields["email"] = self.normalize_email(email.strip())
        mobile = extra_fields.get("mobile", "")
        if mobile:
            extra_fields["mobile"] = mobile.strip()
        user = self.model(username=username, **extra_fields)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.full_clean()
        user.save(using=self._db)
        return user

    def create_user(self, username, password=None, **extra_fields):
        if extra_fields.get("is_staff") or extra_fields.get("is_superuser"):
            raise ValueError("create_user() cannot grant staff or superuser privileges.")
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        extra_fields.setdefault("is_active", True)
        return self._create_user(username, password, **extra_fields)

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("A superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("A superuser must have is_superuser=True.")
        return self._create_user(username, password, **extra_fields)
