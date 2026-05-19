from __future__ import annotations

from typing import Literal

from langgraph.graph import END, StateGraph

from app.Agent.state import AgentState
from app.Agent.nodes.planner import planner_node
from app.Agent.nodes.executor import executor_node
from app.Agent.nodes.validator import validator_node


def _route_from_planner(state: AgentState) -> Literal["executor", "end"]:
    # if planner produced a tool_request -> executor, else end (respond)
    if state.get("tool_request"):
        return "executor"
    return "end"


def _route_from_validator(state: AgentState) -> Literal["planner", "end"]:
    validation = state.get("validation") or {}

    if validation.get("ok"):
        return "end"

    retryable = bool(validation.get("retryable"))
    retry_count = int(state.get("retry_count") or 0)
    max_retries = int(state.get("max_retries") or 0)

    if retryable and retry_count < max_retries:
        state["retry_count"] = retry_count + 1

        state["tool_request"] = None
        state["tool_result"] = None
        return "planner"
        

    return "end"


def build_agent_graph():
    g = StateGraph(AgentState)
    g.add_node("planner", planner_node)
    g.add_node("executor", executor_node)
    g.add_node("validator", validator_node)

    g.set_entry_point("planner")
    g.add_conditional_edges("planner", _route_from_planner, {"executor": "executor", "end": END})
    g.add_edge("executor", "validator")
    g.add_conditional_edges("validator", _route_from_validator, {"planner": "planner", "end": END})

    return g.compile()


agent_graph = build_agent_graph()
