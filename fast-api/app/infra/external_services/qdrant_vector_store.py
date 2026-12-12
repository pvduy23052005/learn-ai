import uuid

from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import (
  Distance,
  FieldCondition,
  Filter,
  MatchAny,
  MatchValue,
  PayloadSchemaType,
  PointStruct,
  VectorParams,
)

from app.application.abstractions.vector_store import (
  AbstractVectorStore,
  VectorSearchResult,
)
from app.domain.document import DocumentChunk


class QdrantVectorStore(AbstractVectorStore):
  def __init__(self, client: QdrantClient, collection_name: str):
    self._client = client
    self._collection_name = collection_name

  def ensure_collection(self, vector_size: int) -> None:
    if self._client.collection_exists(self._collection_name):
      return

    self._client.create_collection(
      collection_name=self._collection_name,
      vectors_config=VectorParams(
        size=vector_size,
        distance=Distance.COSINE,
      ),
    )
    self._client.create_payload_index(
      collection_name=self._collection_name,
      field_name="doc_id",
      field_schema=PayloadSchemaType.INTEGER,
    )
    self._client.create_payload_index(
      collection_name=self._collection_name,
      field_name="content_hash",
      field_schema=PayloadSchemaType.KEYWORD,
    )

  def upsert_chunks(
    self,
    chunks: list[DocumentChunk],
    vectors: list[list[float]],
  ) -> None:
    if not chunks:
      return
    if len(chunks) != len(vectors):
      raise ValueError("Số lượng chunks và vectors không khớp")

    points = [
      PointStruct(
        id=self._build_point_id(chunk),
        vector=vector,
        payload={
          "doc_id": chunk.metadata.doc_id,
          "filename": chunk.metadata.filename,
          "section": chunk.metadata.section,
          "chunk_index": chunk.chunk_index,
          "content_hash": chunk.content_hash,
          "token_count": chunk.token_count,
          "content": chunk.content,
        },
      )
      for chunk, vector in zip(chunks, vectors, strict=True)
    ]
    self._client.upsert(
      collection_name=self._collection_name,
      points=points,
    )

  def delete_by_doc_id(self, doc_id: int) -> None:
    try:
      self._client.delete(
        collection_name=self._collection_name,
        points_selector=Filter(
          must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))]
        ),
      )
    except UnexpectedResponse as error:
      if error.status_code == 404:
        return
      raise

  def delete_by_hashes(self, doc_id: int, content_hashes: list[str]) -> None:
    if not content_hashes:
      return

    self._client.delete(
      collection_name=self._collection_name,
      points_selector=Filter(
        must=[
          FieldCondition(key="doc_id", match=MatchValue(value=doc_id)),
          FieldCondition(
            key="content_hash",
            match=MatchAny(any=content_hashes),
          ),
        ]
      ),
    )

  def search(
    self,
    query_vector: list[float],
    limit: int = 5,
    doc_id: int | None = None,
  ) -> list[VectorSearchResult]:
    query_filter = (
      Filter(
        must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))]
      )
      if doc_id is not None
      else None
    )
    try:
      response = self._client.query_points(
        collection_name=self._collection_name,
        query=query_vector,
        query_filter=query_filter,
        limit=limit,
        with_payload=True,
      )
    except UnexpectedResponse as error:
      if error.status_code == 404:
        return []
      raise
    results: list[VectorSearchResult] = []
    for point in response.points:
      payload = point.payload or {}
      results.append(
        VectorSearchResult(
          doc_id=int(payload.get("doc_id", 0)),
          filename=str(payload.get("filename", "")),
          section=str(payload.get("section", "")),
          chunk_index=int(payload.get("chunk_index", 0)),
          content=str(payload.get("content", "")),
          content_hash=str(payload.get("content_hash", "")),
          score=float(point.score),
        )
      )
    return results

  def _build_point_id(self, chunk: DocumentChunk) -> str:
    raw_key = f"{chunk.metadata.doc_id}:{chunk.chunk_index}:{chunk.content_hash}"
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, raw_key))
