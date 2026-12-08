from dataclasses import dataclass

from app.domain.exceptions import BadRequestError
from app.domain.product import AbstractProductRepository, Product


@dataclass(frozen=True)
class CreateProductInput:
  name: str
  price: float


class CreateProductUseCase:
  def __init__(self, product_repo: AbstractProductRepository):
    self.product_repo = product_repo

  def execute(self, dto: CreateProductInput) -> Product:
    if dto.price <= 0:
      raise BadRequestError("Giá sản phẩm phải lớn hơn 0")

    if self.product_repo.get_by_name(dto.name):
      raise BadRequestError(f"Sản phẩm '{dto.name}' đã tồn tại")

    new_product = Product(id=None, name=dto.name.strip(), price=dto.price)
    return self.product_repo.create(new_product)
