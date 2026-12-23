from sqlalchemy import Column, DateTime, ForeignKey, Integer
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from src.database import Base


class PurchaseConfirmation(Base):
    """Aviso de compra pendiente de enviar.

    Se guarda en la misma transacción que la venta, así que no se pierde aunque RabbitMQ
    no responda. `sent_at` evita que un mensaje repetido se procese dos veces.
    """

    __tablename__ = "purchase_confirmations"

    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    published_at = Column(DateTime(timezone=True))
    sent_at = Column(DateTime(timezone=True))

    ticket = relationship("Ticket")
