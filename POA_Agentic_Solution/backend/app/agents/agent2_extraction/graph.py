# Purpose: Compiles the Agent 2 LangGraph subgraph connecting extract_facts → rehydrate_pii.

from __future__ import annotations

from functools import partial
from typing import List

from langgraph.graph import END, StateGraph

from app.agents.agent2_extraction.nodes import Agent2Nodes
from app.schemas.rule_pack import RequiredFieldDef
from app.schemas.state import PoACaseState


def build_agent2_graph(
    required_fields: List[RequiredFieldDef],
    nodes: Agent2Nodes | None = None,
):
    """Builds the LangGraph subgraph for Agent 2 (Extraction + Step-6 Re-hydration)."""
    agent2 = nodes or Agent2Nodes()
    workflow = StateGraph(PoACaseState)

    workflow.add_node(
        "extract_facts",
        partial(agent2.extract_facts_node, required_fields=required_fields),
    )
    workflow.add_node("rehydrate_pii", agent2.rehydrate_pii_node)

    workflow.set_entry_point("extract_facts")
    workflow.add_edge("extract_facts", "rehydrate_pii")
    workflow.add_edge("rehydrate_pii", END)

    return workflow.compile()