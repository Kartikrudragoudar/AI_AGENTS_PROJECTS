# Purpose: Top-level LangGraph supervisor orchestrating Agent 1 → Agent 2 → Agent 3, including conditional routing for HITL short-circuits and the bounded MAX 1 Agent 3 → Agent 2 gap loopback.

from __future__ import annotations
from typing import Literal
from langgraph.graph import END, StateGraph

from app.agents.agent1_detection.graph import build_agent1_graph
from app.agents.agent1_detection.nodes import Agent1Nodes
from app.agents.agent2_extraction.graph import build_agent2_graph
from app.agents.agent2_extraction.nodes import Agent2Nodes
from app.agents.agent3_validation.graph import build_agent3_graph
from app.agents.agent3_validation.nodes import Agent3Nodes
from app.schemas.rule_pack import JurisdictionRulePack
from app.schemas.state import PoACaseState


def _route_after_agent1(state: PoACaseState) -> Literal["agent2", "end"]:
    if state.requires_hitl or not state.poa_detected:
        return "end"
    return "agent2"


def _route_after_agent2(state: PoACaseState) -> Literal["agent3", "end"]:
    if state.requires_hitl:
        return "end"
    return "agent3"


def _route_after_agent3(state: PoACaseState) -> Literal["agent2", "end"]:
    if state.extraction_gap_request and not state.requires_hitl:
        return "agent2"
    return "end"


def build_supervisor_graph(
    rule_pack: JurisdictionRulePack,
    agent1_nodes: Agent1Nodes | None = None,
    agent2_nodes: Agent2Nodes | None = None,
    agent3_nodes: Agent3Nodes | None = None,
):
    """Compiles the end-to-end 3-agent PoA compliance graph for a given Rule Pack."""
    agent1_sub = build_agent1_graph(rule_pack.intake_signals, nodes=agent1_nodes)
    agent2_sub = build_agent2_graph(rule_pack.required_fields, nodes=agent2_nodes)
    agent3_sub = build_agent3_graph(rule_pack.validation_rules, nodes=agent3_nodes)

    workflow = StateGraph(PoACaseState)
    workflow.add_node("agent1", agent1_sub)
    workflow.add_node("agent2", agent2_sub)
    workflow.add_node("agent3", agent3_sub)

    workflow.set_entry_point("agent1")
    workflow.add_conditional_edges(
        "agent1",
        _route_after_agent1,
        {"agent2": "agent2", "end": END},
    )
    workflow.add_conditional_edges(
        "agent2",
        _route_after_agent2,
        {"agent3": "agent3", "end": END},
    )
    workflow.add_conditional_edges(
        "agent3",
        _route_after_agent3,
        {"agent2": "agent2", "end": END},
    )

    return workflow.compile()