from langchain_core.tools import BaseTool, tool

from app.application.use_cases.list_documents_use_case import (
  ListDocumentsInput,
  ListDocumentsUseCase,
)
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
  SearchDocumentsUseCase,
)
from app.infra.agent_graph.constants import _MAX_TOOL_OUTPUT_CHARS


def _truncate_output(text: str) -> str:
  if len(text) <= _MAX_TOOL_OUTPUT_CHARS:
    return text
  return (
    text[:_MAX_TOOL_OUTPUT_CHARS]
    + f"\n... [Đã cắt bớt, tổng gốc {len(text)} ký tự]"
  )


def build_langgraph_tools(
  list_use_case: ListDocumentsUseCase,
  search_use_case: SearchDocumentsUseCase,
) -> list[BaseTool]:
  """Tạo danh sách LangChain @tool bọc quanh các Use Case có sẵn."""

  @tool
  def list_documents() -> str:
    """Liệt kê tất cả tài liệu hiện có trong hệ thống (gồm doc_id và filename).
    Dùng khi người dùng hỏi hệ thống có những file nào, hoặc khi cần biết doc_id
    trước khi tìm kiếm trong một tài liệu cụ thể.
    """
    try:
      output = list_use_case.execute(ListDocumentsInput(limit=50, offset=0))
      if not output.documents:
        return "Hiện chưa có tài liệu nào trong hệ thống."
      return _truncate_output(
        "\n".join(
          f"- doc_id={doc.id}: {doc.filename} (version={doc.version})"
          for doc in output.documents
        )
      )
    except Exception as e:  # noqa: BLE001
      return f"Lỗi khi lấy danh sách tài liệu: {e}"

  @tool
  def search_documents(
    query: str,
    doc_id: int | None = None,
    limit: int = 5,
  ) -> str:
    """Tìm kiếm các đoạn văn bản liên quan trong kho tài liệu nội bộ (PDF, DOCX).
    Dùng khi người dùng hỏi thông tin, kiến thức, quy trình trong tài liệu.
    KHÔNG dùng cho câu chào hỏi xã giao.

    Args:
      query: Câu truy vấn tìm kiếm đầy đủ từ khóa.
      doc_id: ID của tài liệu nếu chỉ muốn tìm trong 1 file.
      limit: Số đoạn kết quả tối đa (1-10, mặc định 5).
    """
    try:
      safe_limit = max(1, min(limit, 10))
      output = search_use_case.execute(
        SearchDocumentsInput(
          query=query.strip(),
          doc_id=doc_id,
          limit=safe_limit,
        )
      )
      if not output.results:
        return "Không tìm thấy đoạn tài liệu nào khớp với truy vấn."
      joined = "\n\n---\n\n".join(
        f"[{idx}] doc_id={item.doc_id} | file={item.filename} | "
        f"section={item.section or 'N/A'} | score={item.score:.4f}\n{item.content}"
        for idx, item in enumerate(output.results, start=1)
      )
      return _truncate_output(joined)
    except Exception as e:  # noqa: BLE001
      return f"Lỗi khi tìm kiếm tài liệu: {e}"

  return [list_documents, search_documents]
