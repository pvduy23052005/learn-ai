from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateProductRequest(BaseModel):
  model_config = ConfigDict(str_strip_whitespace=True)

  name: str = Field(..., max_length=100)
  price: float

  @field_validator("name")
  @classmethod
  def validate_name_not_empty(cls, value: str) -> str:
    if not value:
      raise ValueError("Tên sản phẩm không được để trống")
    return value

  @field_validator("price")
  @classmethod
  def validate_price_positive(cls, value: float) -> float:
    if value <= 0:
      raise ValueError("Giá sản phẩm phải lớn hơn 0")
    return value


class ProductResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  id: int
  name: str
  price: float
