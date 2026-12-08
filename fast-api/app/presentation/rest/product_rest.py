from fastapi import APIRouter, Depends

from app.application.use_cases.product_use_cases import (
  CreateProductInput,
  CreateProductUseCase,
)
from app.infra.dependencies import get_create_product_use_case
from app.presentation.product_schema import CreateProductRequest, ProductResponse

router = APIRouter(prefix="/products", tags=["Products"])

@router.post("", response_model=ProductResponse, status_code=201)
def create_product(
  body: CreateProductRequest,
  use_case: CreateProductUseCase = Depends(get_create_product_use_case),
):
  dto = CreateProductInput(name=body.name, price=body.price)
  return use_case.execute(dto)
