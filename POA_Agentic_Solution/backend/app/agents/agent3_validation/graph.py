# Purpose: Compiles the standalone Agent 3 LangGraph subgraph.

from __future__ import annotations

from functools import partial
from typing import List

from langgraph.graph import END, StateGraph

from app.agents.agent3_validation.nodes import Agent3Nodes
from app.schemas.rule_pack import ValidationRuleDef
from app.schemas.state import PoACaseState


def build_agent3_graph(
    validation_rules: List[ValidationRuleDef],
    nodes: Agent3Nodes | None = None,
):
    """Builds the LangGraph subgraph for Agent 3 (Validation)."""
    agent3 = nodes or Agent3Nodes()
    workflow = StateGraph(PoACaseState)

    workflow.add_node(
        "validate_rules",
        partial(agent3.validate_rules_node, validation_rules=validation_rules),
    )
    workflow.set_entry_point("validate_rules")
    workflow.add_edge("validate_rules", END)

    return workflow.compile()