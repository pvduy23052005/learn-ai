from enum import StrEnum

MAX_TOOL_OUTPUT_CHARS: int = 4000
PREVIEW_CHARS: int = 200
LIST_DOCUMENTS_LIMIT: int = 50
MIN_TOOL_LIMIT: int = 1
MAX_TOOL_LIMIT: int = 10
DEFAULT_TOOL_LIMIT: int = 5


class NodeName(StrEnum):
  AGENT = "agent"
  TOOLS = "tools"
  INSPECT_TOOLS = "inspect_tools"


class ToolName(StrEnum):
  LIST_DOCUMENTS = "list_documents"
  SEARCH_DOCUMENTS = "search_documents"
  GET_DOCUMENT_CHUNKS = "get_document_chunks"


class RouteKey(StrEnum):
  GO_TOOLS = "go_tools"
  FINISH = "finish"
