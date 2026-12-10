from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infra.configs.postgres import Base

if TYPE_CHECKING:
  from app.infra.database.models.document_model import DocumentModel


class DocumentChunkModel(Base):
  __tablename__ = "document_chunks"

  id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
  doc_id: Mapped[int] = mapped_column(
    ForeignKey("documents.id", ondelete="CASCADE"), index=True
  )
  chunk_index: Mapped[int] = mapped_column(Integer)
  content: Mapped[str] = mapped_column(Text)
  content_hash: Mapped[str] = mapped_column(String(64), index=True)
  token_count: Mapped[int] = mapped_column(Integer)
  section: Mapped[str] = mapped_column(String(512), default="")

  document: Mapped["DocumentModel"] = relationship(back_populates="chunks")
