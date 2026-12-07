from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
  model_config = ConfigDict(from_attributes=True)

  id: int
  filename: str
  content_type: str | None
  size: int
  content: str
