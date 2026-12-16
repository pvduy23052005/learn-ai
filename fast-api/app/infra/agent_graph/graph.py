from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode

from app.infra.agent_graph.constants import NodeName, RouteKey
from app.infra.agent_graph.edges import route_after_agent
from app.infra.agent_graph.nodes import make_call_agent_node


def build_agent_graph(
  llm: BaseChatModel,
  tools: list[BaseTool],
  system_instruction: str,
) -> CompiledStateGraph:
  """Lắp ráp StateGraph ReAct hoàn chỉnh từ các module rời."""
  llm_with_tools = llm.bind_tools(tools)

  graph = StateGraph(MessagesState)
  graph.add_node(NodeName.AGENT, make_call_agent_node(llm_with_tools, system_instruction))
  graph.add_node(NodeName.TOOLS, ToolNode(tools))

  graph.add_edge(START, NodeName.AGENT)
  graph.add_conditional_edges(
    NodeName.AGENT,
    route_after_agent,
    {
      RouteKey.GO_TOOLS: NodeName.TOOLS,
      RouteKey.FINISH: END,
    },
  )
  graph.add_edge(NodeName.TOOLS, NodeName.AGENT)

  return graph.compile()
