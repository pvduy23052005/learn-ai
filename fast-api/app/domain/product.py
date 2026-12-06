from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class Product:
  id: int | None
  name: str
  price: float


class AbstractProductRepository(ABC):
  @abstractmethod
  def get_by_name(self, name: str) -> Product | None:
    pass

  @abstractmethod
  def create(self, product: Product) -> Product:
    pass
