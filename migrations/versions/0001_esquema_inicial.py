"""Esquema inicial

Reproduce las tablas que antes creaba la aplicación al arrancar. Todo se crea solo si no
existe, de modo que en una base ya desplegada esta revisión no cambia nada.
"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

user_role = sa.Enum("ADMIN", "USER", name="userrole", create_type=False)
ticket_status = sa.Enum("AVAILABLE", "LOCKED", "SOLD", name="ticketstatus", create_type=False)


def upgrade() -> None:
    if op.get_context().dialect.name == "postgresql":
        # PostgreSQL no admite CREATE TYPE IF NOT EXISTS.
        for enum in (user_role, ticket_status):
            values = ", ".join(f"'{value}'" for value in enum.enums)
            op.execute(
                f"DO $$ BEGIN CREATE TYPE {enum.name} AS ENUM ({values}); "
                "EXCEPTION WHEN duplicate_object THEN NULL; END $$"
            )

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(), nullable=False),
        sa.Column("hashed_password", sa.String(), nullable=False),
        sa.Column("full_name", sa.String()),
        sa.Column("phone_number", sa.String()),
        sa.Column("is_active", sa.Boolean()),
        sa.Column("role", user_role),
        sa.Column("active_token_hash", sa.String()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        if_not_exists=True,
    )
    op.create_index("ix_users_id", "users", ["id"], if_not_exists=True)
    op.create_index("ix_users_email", "users", ["email"], unique=True, if_not_exists=True)

    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("date", sa.DateTime(), nullable=False),
        sa.Column("location", sa.String(), nullable=False),
        if_not_exists=True,
    )
    op.create_index("ix_events_id", "events", ["id"], if_not_exists=True)
    op.create_index("ix_events_name", "events", ["name"], if_not_exists=True)

    op.create_table(
        "tickets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_id", sa.Integer(), sa.ForeignKey("events.id"), nullable=False),
        sa.Column("seat_number", sa.String(), nullable=False),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("status", ticket_status),
        sa.Column("owner_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("updated_at", sa.DateTime(timezone=True)),
        if_not_exists=True,
    )
    op.create_index("ix_tickets_id", "tickets", ["id"], if_not_exists=True)


def downgrade() -> None:
    op.drop_table("tickets")
    op.drop_table("events")
    op.drop_table("users")
    if op.get_context().dialect.name == "postgresql":
        op.execute("DROP TYPE ticketstatus")
        op.execute("DROP TYPE userrole")
