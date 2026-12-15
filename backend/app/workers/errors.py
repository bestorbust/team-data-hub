from sqlalchemy.exc import DBAPIError

from app.integrations.base import ProviderError


def describe_error(exc):

    if isinstance(exc, DBAPIError):

        original = exc.orig

        code = getattr(original, "sqlstate", None)

        diagnostic = getattr(original, "diag", None)

        parts = [
            type(original).__name__,
            f"SQLSTATE={code}"
        ]

        if diagnostic:

            for field in [
                "table_name",
                "column_name",
                "constraint_name"
            ]:

                value = getattr(diagnostic, field, None)

                if value:
                    parts.append(f"{field}={value}")

            if code in {"42P01", "42703"}:

                message = getattr(
                    diagnostic, "message_primary", None
                )

                if message:
                    parts.append(message)

        return " | ".join(parts)

    if isinstance(exc, ProviderError):
        return str(exc)

    return type(exc).__name__