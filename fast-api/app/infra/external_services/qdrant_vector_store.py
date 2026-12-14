import math
import re
import unicodedata
import uuid
import zlib
from collections import Counter

from qdrant_client import QdrantClient
from qdrant_client.http.exceptions import UnexpectedResponse
from qdrant_client.models import (
  Distance,
  FieldCondition,
  Filter,
  Fusion,
  FusionQuery,
  MatchAny,
  MatchValue,
  Modifier,
  PayloadSchemaType,
  PointStruct,
  Prefetch,
  SparseVector,
  SparseVectorParams,
  VectorParams,
)

from app.application.abstractions.vector_store import (
  AbstractVectorStore,
  VectorSearchResult,
)
from app.domain.document import DocumentChunk

DENSE_VECTOR_NAME: str = "dense"
SPARSE_VECTOR_NAME: str = "sparse"
_TOKEN_PATTERN: re.Pattern[str] = re.compile(r"\w+", re.UNICODE)


def encode_sparse_text(text: str) -> SparseVector:
  normalized: str = unicodedata.normalize("NFC", text.lower())
  tokens: list[str] = _TOKEN_PATTERN.findall(normalized)
  if not tokens:
    return SparseVector(indices=[], values=[])

  index_tf: Counter[int] = Counter()
  for token in tokens:
    index: int = zlib.crc32(token.encode("utf-8")) & 0x7FFFFFFF
    index_tf[index] += 1

  sorted_indices: list[int] = sorted(index_tf.keys())
  values: list[float] = [1.0 + math.log(index_tf[idx]) for idx in sorted_indices]
  return SparseVector(indices=sorted_indices, values=values)


class QdrantVectorStore(AbstractVectorStore):
  def __init__(self, client: QdrantClient, collection_name: str):
    self._client = client
    self._collection_name = collection_name

  def ensure_collection(self, vector_size: int) -> None:
    if self._client.collection_exists(self._collection_name):
      return

    self._client.create_collection(
      collection_name=self._collection_name,
      vectors_config={
        DENSE_VECTOR_NAME: VectorParams(
          size=vector_size,
          distance=Distance.COSINE,
        ),
      },
      sparse_vectors_config={
        SPARSE_VECTOR_NAME: SparseVectorParams(
          modifier=Modifier.IDF,
        ),
      },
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
        vector={
          DENSE_VECTOR_NAME: vector,
          SPARSE_VECTOR_NAME: encode_sparse_text(chunk.content),
        },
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
    query_text: str | None = None,
  ) -> list[VectorSearchResult]:
    query_filter = (
      Filter(must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))])
      if doc_id is not None
      else None
    )
    sparse_query: SparseVector | None = (
      encode_sparse_text(query_text) if query_text else None
    )
    use_hybrid: bool = sparse_query is not None and bool(sparse_query.indices)

    try:
      if use_hybrid:
        prefetch_limit: int = max(limit * 4, 20)
        response = self._client.query_points(
          collection_name=self._collection_name,
          prefetch=[
            Prefetch(
              query=query_vector,
              using=DENSE_VECTOR_NAME,
              filter=query_filter,
              limit=prefetch_limit,
            ),
            Prefetch(
              query=sparse_query,
              using=SPARSE_VECTOR_NAME,
              filter=query_filter,
              limit=prefetch_limit,
            ),
          ],
          query=FusionQuery(fusion=Fusion.RRF),
          limit=limit,
          with_payload=True,
        )
      else:
        response = self._client.query_points(
          collection_name=self._collection_name,
          query=query_vector,
          using=DENSE_VECTOR_NAME,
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
