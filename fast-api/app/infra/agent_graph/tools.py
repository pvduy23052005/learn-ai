from langchain_core.tools import BaseTool, tool

from app.application.use_cases.get_document_chunks_use_case import (
  GetDocumentChunksInput,
  GetDocumentChunksUseCase,
)
from app.application.use_cases.list_documents_use_case import (
  ListDocumentsInput,
  ListDocumentsUseCase,
)
from app.application.use_cases.search_documents_use_case import (
  SearchDocumentsInput,
  SearchDocumentsUseCase,
)
from app.infra.agent_graph.constants import (
  DEFAULT_TOOL_LIMIT,
  LIST_DOCUMENTS_LIMIT,
  MAX_TOOL_LIMIT,
  MAX_TOOL_OUTPUT_CHARS,
  MIN_TOOL_LIMIT,
  ToolName,
)
from app.infra.agent_graph.state import SourceRef


def _truncate_output(
  text: str,
  max_chars: int = MAX_TOOL_OUTPUT_CHARS,
) -> str:
  if len(text) <= max_chars:
    return text
  return (
    text[:max_chars]
    + f"\n... [Đã cắt bớt, tổng gốc {len(text)} ký tự]"
  )


def build_langgraph_tools(
  list_use_case: ListDocumentsUseCase,
  search_use_case: SearchDocumentsUseCase,
  get_chunks_use_case: GetDocumentChunksUseCase,
  max_output_chars: int = MAX_TOOL_OUTPUT_CHARS,
) -> list[BaseTool]:

  @tool(ToolName.LIST_DOCUMENTS)
  def list_documents() -> str:
    """Liệt kê danh sách các tài liệu hiện có trong hệ thống kèm doc_id, tên file, version và total_chunks.
    Dùng khi người dùng hỏi hệ thống có những tài liệu nào, xem kích thước tài liệu,
    hoặc cần xác định doc_id trước khi tìm kiếm hay đọc chunk.
    """
    try:
      output = list_use_case.execute(
        ListDocumentsInput(limit=LIST_DOCUMENTS_LIMIT, offset=0)
      )
      if not output.documents:
        return "Hiện chưa có tài liệu nào trong hệ thống."
      return _truncate_output(
        "\n".join(
          f"- doc_id={doc.id}: {doc.filename} "
          f"(version={doc.version}, total_chunks={doc.total_chunks})"
          for doc in output.documents
        ),
        max_output_chars,
      )
    except Exception as e:  # noqa: BLE001
      return f"Lỗi khi lấy danh sách tài liệu: {e}"

  @tool(ToolName.SEARCH_DOCUMENTS, response_format="content_and_artifact")
  def search_documents(
    query: str,
    doc_id: int | None = None,
    limit: int = DEFAULT_TOOL_LIMIT,
  ) -> tuple[str, list[SourceRef]]:
    """Tìm kiếm các đoạn văn bản liên quan trong kho tài liệu nội bộ (PDF, DOCX).
    Dùng khi người dùng hỏi thông tin, kiến thức, quy trình trong tài liệu.
    KHÔNG dùng cho câu chào hỏi xã giao.

    Args:
      query: Câu truy vấn tìm kiếm đầy đủ từ khóa.
      doc_id: ID số nguyên của tài liệu (KHÔNG truyền tên file). Nếu chưa biết doc_id, gọi `list_documents` trước hoặc bỏ trống.
      limit: Số đoạn kết quả tối đa (1-10, mặc định 5).
    """
    try:
      safe_limit = max(MIN_TOOL_LIMIT, min(limit, MAX_TOOL_LIMIT))
      output = search_use_case.execute(
        SearchDocumentsInput(
          query=query.strip(),
          doc_id=doc_id,
          limit=safe_limit,
        )
      )
      if not output.results:
        return "Không tìm thấy đoạn tài liệu nào khớp với truy vấn.", []
      sources: list[SourceRef] = [
        SourceRef(
          doc_id=item.doc_id,
          filename=item.filename,
          chunk_index=item.chunk_index,
          section=item.section,
          score=round(item.score, 4),
        )
        for item in output.results
      ]
      joined = "\n\n---\n\n".join(
        f"[{idx}] doc_id={item.doc_id} | file={item.filename} | "
        f"chunk={item.chunk_index} | section={item.section or 'N/A'} | "
        f"score={item.score:.4f}\n{item.content}"
        for idx, item in enumerate(output.results, start=1)
      )
      return _truncate_output(joined, max_output_chars), sources
    except Exception as e:  # noqa: BLE001
      return f"Lỗi khi tìm kiếm tài liệu: {e}", []

  @tool(ToolName.GET_DOCUMENT_CHUNKS)
  def get_document_chunks(
    doc_id: int,
    start_chunk: int = 0,
    limit: int = DEFAULT_TOOL_LIMIT,
  ) -> str:
    """Đọc tuần tự một lát cắt các đoạn (chunk) của tài liệu theo doc_id.
    Dùng khi cần đọc tiếp các chunk liền kề sau khi tìm kiếm bằng `search_documents`,
    hoặc đọc từng phần để tóm tắt tài liệu.
    KHÔNG dùng thay cho `search_documents` khi chỉ cần tra cứu một ý cụ thể.

    Args:
      doc_id: ID số nguyên của tài liệu cần đọc (KHÔNG truyền tên file; nếu chưa biết hãy gọi `list_documents` trước).
      start_chunk: Vị trí chunk bắt đầu đọc (từ 0, mặc định 0).
      limit: Số chunk tối đa trả về mỗi lần (1-10, mặc định 5).
    """
    try:
      safe_start = max(0, start_chunk)
      safe_limit = max(MIN_TOOL_LIMIT, min(limit, MAX_TOOL_LIMIT))
      chunk_slice = get_chunks_use_case.execute(
        GetDocumentChunksInput(
          doc_id=doc_id,
          start_chunk=safe_start,
          limit=safe_limit,
        )
      )
      doc = chunk_slice.document
      header = (
        f"doc_id={doc.id} | file={doc.filename} | "
        f"version={doc.version} | total_chunks={doc.total_chunks}"
      )
      if not chunk_slice.chunks:
        return (
          f"{header}\nKhông có chunk nào trong khoảng "
          f"[{safe_start}..{safe_start + safe_limit - 1}]."
        )

      first_idx = chunk_slice.chunks[0].chunk_index
      last_idx = chunk_slice.chunks[-1].chunk_index
      progress = (
        f"showing={first_idx}..{last_idx} | next_start_chunk={last_idx + 1}"
        if last_idx + 1 < doc.total_chunks
        else f"showing={first_idx}..{last_idx} | đã đến cuối tài liệu"
      )
      body = "\n\n---\n\n".join(
        f"[chunk={chunk.chunk_index}] section={chunk.metadata.section or 'N/A'}\n"
        f"{chunk.content}"
        for chunk in chunk_slice.chunks
      )
      return _truncate_output(f"{header} | {progress}\n\n{body}", max_output_chars)
    except Exception as e:  # noqa: BLE001
      return f"Lỗi khi lấy chunk tài liệu: {e}"

  return [list_documents, search_documents, get_document_chunks]
