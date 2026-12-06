from app.domain.product import AbstractProductRepository, Product


class InMemoryDatabase:
  def __init__(self):
    self.products: dict[int, Product] = {}
    self.next_id: int = 1


class InMemoryProductRepository(AbstractProductRepository):
  def __init__(self, db: InMemoryDatabase):
    self.db = db

  def get_by_name(self, name: str) -> Product | None:
    target = name.strip().lower()
    for product in self.db.products.values():
      if product.name.lower() == target:
        return product
    return None

  def create(self, product: Product) -> Product:
    created = Product(
      id=self.db.next_id,
      name=product.name,
      price=product.price,
    )
    assert created.id is not None
    self.db.products[created.id] = created
    self.db.next_id += 1
    return created
