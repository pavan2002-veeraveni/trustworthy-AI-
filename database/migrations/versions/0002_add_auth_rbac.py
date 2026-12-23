"""add authentication and RBAC fields to users

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("email", sa.String(length=120), nullable=True))
    op.add_column("users", sa.Column("full_name", sa.String(length=120), nullable=False, server_default=""))
    op.add_column("users", sa.Column("role", sa.String(length=20), nullable=False, server_default="end-user"))
    op.add_column("users", sa.Column("password_hash", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.create_unique_constraint(op.f("uq_users_email"), "users", ["email"])
    op.create_index(op.f("ix_users_role"), "users", ["role"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_users_role"), table_name="users")
    op.drop_constraint(op.f("uq_users_email"), "users", type_="unique")
    op.drop_column("users", "is_active")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "role")
    op.drop_column("users", "full_name")
    op.drop_column("users", "email")
