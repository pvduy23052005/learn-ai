from app.application.document_use_cases import UploadDocumentUseCase
from app.application.product_use_cases import CreateProductUseCase
from app.infra.database import (
  InMemoryDatabase,
  InMemoryDocumentRepository,
  InMemoryProductRepository,
)

_db = InMemoryDatabase()


def get_create_product_use_case() -> CreateProductUseCase:
  return CreateProductUseCase(product_repo=InMemoryProductRepository(db=_db))


def get_upload_document_use_case() -> UploadDocumentUseCase:
  return UploadDocumentUseCase(document_repo=InMemoryDocumentRepository(db=_db))
