from pydantic import BaseModel, ConfigDict


class CreateProductRequest(BaseModel):
  name: str
  price: float


class ProductResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  id: int
  name: str
  price: float
