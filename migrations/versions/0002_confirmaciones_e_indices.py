"""Confirmaciones de compra e índices de tickets

Solo añade objetos: el código anterior sigue funcionando con la base ya migrada. Falla, sin
aplicar nada, si un mismo evento tiene asientos repetidos.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("uq_tickets_event_seat", "tickets", ["event_id", "seat_number"], unique=True)
    op.create_index("ix_tickets_owner_id", "tickets", ["owner_id"])

    op.create_table(
        "purchase_confirmations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ticket_id", sa.Integer(), sa.ForeignKey("tickets.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_table("purchase_confirmations")
    op.drop_index("ix_tickets_owner_id", "tickets")
    op.drop_index("uq_tickets_event_seat", "tickets")
