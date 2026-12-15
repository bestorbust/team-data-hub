import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_engine
from app.models import Role, User


def seed():
    email = os.getenv(
        "INITIAL_ADMIN_EMAIL", ""
    ).strip().lower()

    if not email:
        raise RuntimeError(
            "INITIAL_ADMIN_EMAIL is required"
        )

    with Session(get_engine()) as db:

        for role_id in ["admin", "manager", "member"]:

            if db.get(Role, role_id) is None:
                db.add(Role(id=role_id))

        db.flush()

        admin = db.scalar(
            select(User).where(
                User.email == email
            )
        )

        if admin is None:
            db.add(
                User(
                    name="DataHub Admin",
                    email=email,
                    platform_role="admin",
                    is_active=True
                )
            )

            print("Initial administrator created")

        elif admin.platform_role == "admin":
            print("Administrator already exists")

        else:
            raise RuntimeError(
                "Email belongs to a non-admin user"
            )

        db.commit()

        print("Roles and administrator verified")


if __name__ == "__main__":
    seed()