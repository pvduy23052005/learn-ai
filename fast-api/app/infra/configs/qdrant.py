from qdrant_client import QdrantClient

from app.infra.configs.settings import settings


def create_qdrant_client() -> QdrantClient:
  return QdrantClient(
    url=settings.qdrant_url,
    api_key=settings.qdrant_api_key or None,
  )


def check_qdrant_connection(client: QdrantClient) -> bool:
  client.get_collections()
  return True
