from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.runnables import Runnable

from app.infra.agent_graph.constants import ToolName
from app.infra.agent_graph.state import AgentState, SourceRef


def make_call_agent_node(
  llm_with_tools: BaseChatModel | Runnable,
  system_instruction: str,
):
  def call_agent(state: AgentState) -> dict:
    messages = [SystemMessage(content=system_instruction), *state["messages"]]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}

  return call_agent


def inspect_tool_result(state: AgentState) -> dict:
  latest_tool_messages: list[ToolMessage] = []
  for message in reversed(state["messages"]):
    if isinstance(message, ToolMessage):
      latest_tool_messages.append(message)
    else:
      break
  latest_tool_messages.reverse()

  search_attempts = state["search_attempts"]
  best_score = state["best_score"]
  new_sources: list[SourceRef] = []

  for tool_msg in latest_tool_messages:
    if tool_msg.name != ToolName.SEARCH_DOCUMENTS:
      continue
    search_attempts += 1
    artifact = tool_msg.artifact
    if isinstance(artifact, list) and artifact:
      new_sources.extend(artifact)
      best_score = max(best_score, *(src["score"] for src in artifact))

  return {
    "search_attempts": search_attempts,
    "best_score": best_score,
    "sources": new_sources,
  }