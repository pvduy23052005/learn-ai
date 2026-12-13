from datetime import datetime
from typing import TYPE_CHECKING
from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infra.configs.postgres import Base

if TYPE_CHECKING:
  from app.infra.database.models.document_chunk_model import DocumentChunkModel


class DocumentModel(Base):
  __tablename__ = "documents"

  id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
  filename: Mapped[str] = mapped_column(String(512), unique=True, index=True)
  content_type: Mapped[str | None] = mapped_column(String(255), nullable=True)
  size: Mapped[int] = mapped_column(Integer)
  version: Mapped[int] = mapped_column(Integer, default=1)
  content: Mapped[str] = mapped_column(Text)
  created_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True), server_default=func.now()
  )
  updated_at: Mapped[datetime] = mapped_column(
    DateTime(timezone=True),
    server_default=func.now(),
    onupdate=func.now(),
  )

  chunks: Mapped[list["DocumentChunkModel"]] = relationship(
    back_populates="document",
    cascade="all, delete-orphan",
    order_by="DocumentChunkModel.chunk_index",
  )
