from langgraph.graph import MessagesState

from app.infra.agent_graph.constants import RouteKey


def route_after_agent(state: MessagesState) -> RouteKey:
  last_msg = state["messages"][-1]
  if getattr(last_msg, "tool_calls", None):
    return RouteKey.GO_TOOLS
  return RouteKey.FINISH
