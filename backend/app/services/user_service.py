from sqlalchemy import text

from app.database.connection import SessionLocal


def authenticate_user(username, password):

    db = SessionLocal()

    try:

        row = db.execute(
            text("""
                SELECT
                    username,
                    password_hash,
                    role
                FROM users
                WHERE username = :username
                LIMIT 1
            """),
            {
                "username": username
            }
        ).mappings().first()

        if not row:
            return None

        if password != row["password_hash"]:
            return None

        return {
            "username": row["username"],
            "role": row["role"]
        }

    finally:

        db.close()
