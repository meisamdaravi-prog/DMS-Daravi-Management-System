from django.db import connection


def is_disposable_test_database():
    name = str(connection.settings_dict.get("NAME", ""))
    normalized = name.lower()
    return (
        name == ":memory:"
        or normalized.startswith("file:memorydb")
        or normalized.startswith("test_")
        or normalized.endswith("_test")
    )
