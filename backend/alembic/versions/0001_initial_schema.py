"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-14

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.String(length=512), nullable=False),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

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

    op.create_table(
        "constellations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("summary_keywords", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("avg_similarity", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("color", sa.String(length=32), nullable=False, server_default="#6366f1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "thoughts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(1024), nullable=True),
        sa.Column("embedding_model", sa.String(length=160), nullable=True),
        sa.Column("pos_x", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("pos_y", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_custom_pos", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "constellation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("constellations.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_thoughts_user_id", "thoughts", ["user_id"])
    op.create_index("ix_thoughts_constellation_id", "thoughts", ["constellation_id"])

    op.create_table(
        "constellation_edges",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "source_thought_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("thoughts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "target_thought_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("thoughts.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("similarity", sa.Float(), nullable=False),
        sa.Column("band", sa.String(length=24), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
    )
    op.create_index("ix_constellation_edges_source", "constellation_edges", ["source_thought_id"])
    op.create_index("ix_constellation_edges_target", "constellation_edges", ["target_thought_id"])

    op.create_table(
        "whiteboard_notes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "thought_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("thoughts.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "constellation_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("constellations.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("pos_x", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("pos_y", sa.Float(), nullable=False, server_default=sa.text("0")),
        sa.Column("color", sa.String(length=24), nullable=False, server_default="amber"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_whiteboard_notes_thought_id", "whiteboard_notes", ["thought_id"])
    op.create_index("ix_whiteboard_notes_constellation_id", "whiteboard_notes", ["constellation_id"])
    op.create_index("ix_whiteboard_notes_user_id", "whiteboard_notes", ["user_id"])


def downgrade() -> None:
    op.drop_table("whiteboard_notes")
    op.drop_table("constellation_edges")
    op.drop_table("thoughts")
    op.drop_table("constellations")
    op.drop_table("auth_codes")
    op.drop_table("users")
