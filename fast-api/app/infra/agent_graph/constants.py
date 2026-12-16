from enum import StrEnum

_MAX_TOOL_OUTPUT_CHARS: int = 4000
_PREVIEW_CHARS: int = 200


class NodeName(StrEnum):
  AGENT = "agent"
  TOOLS = "tools"


class RouteKey(StrEnum):
  GO_TOOLS = "go_tools"
  FINISH = "finish"
