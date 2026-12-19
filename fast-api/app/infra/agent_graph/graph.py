from app.infra.agent_graph.state import AgentState
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode

from app.infra.agent_graph.constants import NodeName, RouteKey
from app.infra.agent_graph.edges import route_after_agent
from app.infra.agent_graph.nodes import make_call_agent_node, inspect_tool_result

def build_agent_graph(
  llm: BaseChatModel,
  tools: list[BaseTool],
  system_instruction: str,
) -> CompiledStateGraph:
  llm_with_tools = llm.bind_tools(tools)

  graph = StateGraph(AgentState)

  graph.add_node(NodeName.AGENT, make_call_agent_node(llm_with_tools, system_instruction))
  graph.add_node(NodeName.TOOLS, ToolNode(tools))
  graph.add_node(NodeName.INSPECT_TOOLS, inspect_tool_result)

  graph.add_edge(START, NodeName.AGENT)
  
  ## nếu là go_tools thì sang node tool
  graph.add_conditional_edges(
    NodeName.AGENT,
    route_after_agent,
    {
      RouteKey.GO_TOOLS: NodeName.TOOLS,
      RouteKey.FINISH: END,
    },
  )

  graph.add_edge(NodeName.TOOLS, NodeName.INSPECT_TOOLS)
  graph.add_edge(NodeName.INSPECT_TOOLS,NodeName.AGENT)

  return graph.compile()
