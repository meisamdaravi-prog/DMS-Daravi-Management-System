from django.conf import settings


def is_disposable_test_database():
    """Only an explicitly selected test settings module may bypass production confirmation."""
    return bool(getattr(settings, "DMS_TEST_MODE", False))
