from app.application.use_cases.chunk_document_use_case import (
  ChunkDocumentUseCase,
)
from app.application.use_cases.extract_clean_use_case import (
  ExtractAndCleanUseCase,
)
from app.application.use_cases.product_use_cases import CreateProductUseCase
from app.application.use_cases.save_document_use_case import SaveDocumentUseCase
from app.infra.database import (
  InMemoryDatabase,
  InMemoryDocumentRepository,
  InMemoryProductRepository,
)
from app.infra.external_services.chunker import LangChainTextChunker
from app.infra.external_services.extractor import MarkItDownExtractor

_db = InMemoryDatabase()


def get_create_product_use_case() -> CreateProductUseCase:
  return CreateProductUseCase(product_repo=InMemoryProductRepository(db=_db))


def get_extract_and_clean_use_case() -> ExtractAndCleanUseCase:
  return ExtractAndCleanUseCase(file_extractor=MarkItDownExtractor())


def get_chunk_document_use_case() -> ChunkDocumentUseCase:
  return ChunkDocumentUseCase(
    chunker=LangChainTextChunker(),
    document_repo=InMemoryDocumentRepository(db=_db),
  )

def get_save_document_use_case() -> SaveDocumentUseCase:
  return SaveDocumentUseCase(document_repo=InMemoryDocumentRepository(db=_db))
