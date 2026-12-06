from app.application.product_use_cases import CreateProductUseCase
from app.infra.database import InMemoryDatabase, InMemoryProductRepository

_db = InMemoryDatabase()


def get_create_product_use_case() -> CreateProductUseCase:
  """Inject repository implementation into CreateProductUseCase."""
  return CreateProductUseCase(product_repo=InMemoryProductRepository(db=_db))
