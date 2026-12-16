from pydantic import BaseModel, Field

from app.application.abstractions.agent_tool import AgentTool
from app.application.use_cases.list_documents_use_case import (
  ListDocumentsInput,
  ListDocumentsUseCase,
)
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
  SearchDocumentsUseCase,
)
from app.infra.agent_tools.tool_factory import make_pydantic_tool


class SearchDocumentsArgs(BaseModel):
  query: str = Field(
    ...,
    min_length=1,
    description="Câu truy vấn tìm kiếm đầy đủ từ khóa.",
  )
  doc_id: int | None = Field(
    default=None,
    description="ID của tài liệu nếu chỉ muốn tìm trong 1 file.",
  )
  limit: int = Field(
    default=5,
    ge=1,
    le=10,
    description="Số đoạn kết quả tối đa (1-10, mặc định 5).",
  )


def build_document_tools(
  list_use_case: ListDocumentsUseCase,
  search_use_case: SearchDocumentsUseCase,
) -> list[AgentTool]:

  def list_documents(_args: None) -> str:
    output = list_use_case.execute(ListDocumentsInput(limit=50, offset=0))
    if not output.documents:
      return "Hiện chưa có tài liệu nào trong hệ thống."
    return "\n".join(
      f"- doc_id={doc.id}: {doc.filename} (version={doc.version})"
      for doc in output.documents
    )

  def search_documents(args: SearchDocumentsArgs) -> str:
    output = search_use_case.execute(
      SearchDocumentsInput(
        query=args.query.strip(),
        doc_id=args.doc_id,
        limit=args.limit,
      )
    )
    if not output.results:
      return "Không tìm thấy đoạn tài liệu nào khớp với truy vấn."
    return "\n\n---\n\n".join(
      f"[{idx}] doc_id={item.doc_id} | file={item.filename} | "
      f"section={item.section or 'N/A'} | score={item.score:.4f}\n{item.content}"
      for idx, item in enumerate(output.results, start=1)
    )

  return [
    make_pydantic_tool(
      name="list_documents",
      description=(
        "Liệt kê tất cả tài liệu hiện có trong hệ thống (gồm doc_id và filename). "
        "Dùng khi người dùng hỏi hệ thống có những file nào, hoặc khi cần biết doc_id "
        "trước khi tìm kiếm trong một tài liệu cụ thể."
      ),
      handler=list_documents,
    ),
    make_pydantic_tool(
      name="search_documents",
      description=(
        "Tìm kiếm các đoạn văn bản liên quan trong kho tài liệu nội bộ (PDF, DOCX). "
        "Dùng khi người dùng hỏi thông tin, kiến thức, quy trình trong tài liệu. "
        "KHÔNG dùng cho câu chào hỏi xã giao."
      ),
      args_schema=SearchDocumentsArgs,
      handler=search_documents,
    ),
  ]
