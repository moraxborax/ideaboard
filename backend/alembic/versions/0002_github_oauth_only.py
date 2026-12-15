"""github oauth only

Revision ID: 0002_github_oauth_only
Revises: 0001_initial
Create Date: 2026-12-15

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_github_oauth_only"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("auth_codes")

    # Clear legacy email/password test rows before adding NOT NULL github columns
    op.execute("DELETE FROM users")
    op.execute("DELETE FROM constellations")

    op.drop_column("users", "password_hash")
    op.drop_column("users", "is_verified")

    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=True)
    op.add_column("users", sa.Column("github_id", sa.BigInteger(), nullable=False))
    op.add_column("users", sa.Column("github_login", sa.String(length=100), nullable=False))
    op.add_column("users", sa.Column("avatar_url", sa.String(length=512), nullable=True))
    op.create_index("ix_users_github_id", "users", ["github_id"], unique=True)
    op.create_index("ix_users_github_login", "users", ["github_login"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_users_github_login", table_name="users")
    op.drop_index("ix_users_github_id", table_name="users")
    op.drop_column("users", "avatar_url")
    op.drop_column("users", "github_login")
    op.drop_column("users", "github_id")
    op.alter_column("users", "email", existing_type=sa.String(length=320), nullable=False)

    op.add_column("users", sa.Column("password_hash", sa.String(length=512), nullable=False, server_default=""))
    op.add_column("users", sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")))

    op.create_table(
        "auth_codes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("code_hash", sa.String(length=128), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_auth_codes_user_id", "auth_codes", ["user_id"])
