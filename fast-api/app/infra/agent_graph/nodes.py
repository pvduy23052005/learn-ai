from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langchain_core.runnables import Runnable
from langgraph.graph import MessagesState


def make_call_agent_node(
  llm_with_tools: BaseChatModel | Runnable,
  system_instruction: str,
):
  """Tạo Node 'agent' gọi LLM kèm SystemMessage ở đầu."""

  def call_agent(state: MessagesState) -> dict:
    messages = [SystemMessage(content=system_instruction), *state["messages"]]
    response = llm_with_tools.invoke(messages)
    return {"messages": [response]}

  return call_agent
