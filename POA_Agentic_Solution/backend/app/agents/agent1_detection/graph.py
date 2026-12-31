# Purpose: Compiles the Agent 1 LangGraph subgraph connecting scan_input → detect_and_classify.

from __future__ import annotations

from functools import partial
from typing import List
from langgraph.graph import END, StateGraph
from app.agents.agent1_detection.nodes import Agent1Nodes
from app.schemas.rule_pack import IntakeSignal
from app.schemas.state import PoACaseState


def build_agent1_graph(intake_signals: List[IntakeSignal], nodes: Agent1Nodes | None = None):
    """Builds the Stage A/B LangGraph subgraph for Agent 1."""
    agent1 = nodes or Agent1Nodes()
    workflow = StateGraph(PoACaseState)
    workflow.add_node("scan_input", agent1.scan_input_node)
    workflow.add_node(
        "detect_and_classify",
        partial(agent1.detect_and_classify_node, intake_signals=intake_signals),
    )

    workflow.set_entry_point("scan_input")
    workflow.add_edge("scan_input", "detect_and_classify")
    workflow.add_edge("detect_and_classify", END)

    return workflow.compile()