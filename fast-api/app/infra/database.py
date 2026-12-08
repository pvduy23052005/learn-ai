from app.domain.document import AbstractDocumentRepository, Document
from app.domain.product import AbstractProductRepository, Product


class InMemoryDatabase:
  def __init__(self):
    self.products: dict[int, Product] = {}
    self.next_id: int = 1
    self.documents: dict[int, Document] = {}
    self.next_document_id: int = 1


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


class InMemoryDocumentRepository(AbstractDocumentRepository):
  def __init__(self, db: InMemoryDatabase):
    self.db = db

  def get_by_filename(self, filename: str) -> Document | None:
    target = filename.strip().lower()
    for document in self.db.documents.values():
      if document.filename.lower() == target:
        return document
    return None

  def save(self, document: Document) -> Document:
    doc_id = self.db.next_document_id
    for chunk in document.chunks:
      chunk.metadata.doc_id = doc_id

    created = Document(
      id=doc_id,
      filename=document.filename,
      content_type=document.content_type,
      size=document.size,
      content=document.content,
      chunks=document.chunks,
    )
    self.db.documents[doc_id] = created
    self.db.next_document_id += 1
    return created
