from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from ticket_triage.models.base import Base

POLICY_CHUNK_VECTOR_DIM = 1536


class PolicyChunk(Base):
    __tablename__ = "policy_chunks"

    chunk_id: Mapped[str] = mapped_column(Text, primary_key=True)
    document_title: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(
        Vector(POLICY_CHUNK_VECTOR_DIM),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )