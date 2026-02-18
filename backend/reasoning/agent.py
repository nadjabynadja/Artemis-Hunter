"""LangGraph agent definition for Claude-powered intelligence analysis."""

import json
import logging
from datetime import datetime
from typing import Any, TypedDict, Annotated
from uuid import uuid4

import anthropic
from langgraph.graph import StateGraph, END

from backend.config import settings
from backend.reasoning.prompts import (
    INTELLIGENCE_ANALYST_SYSTEM_PROMPT,
    SUMMARIZATION_PROMPT,
)
from backend.reasoning.tools import GraphTools, TOOL_DEFINITIONS

logger = logging.getLogger(__name__)


class AgentState(TypedDict):
    """State maintained across the agent's reasoning steps."""

    query: str
    analyst_id: str
    messages: list[dict[str, Any]]
    tool_calls_made: list[dict[str, Any]]
    entities_referenced: list[str]
    documents_cited: list[str]
    final_answer: str
    reasoning_chain: list[str]
    confidence: str
    iteration: int
    max_iterations: int


class AnalystAgent:
    """LangGraph-based reasoning agent using Claude for intelligence analysis.

    Uses claude-sonnet-4-5 for reasoning and tool orchestration.
    Uses claude-haiku-4-5-20251001 for bulk summarization.
    """

    def __init__(self, graph_tools: GraphTools | None = None) -> None:
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self.tools = graph_tools or GraphTools()
        self.graph = self._build_graph()

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state machine."""
        builder = StateGraph(AgentState)

        builder.add_node("reason", self._reason_step)
        builder.add_node("execute_tools", self._execute_tools_step)
        builder.add_node("synthesize", self._synthesize_step)

        builder.set_entry_point("reason")
        builder.add_conditional_edges(
            "reason",
            self._should_continue,
            {
                "tools": "execute_tools",
                "synthesize": "synthesize",
            },
        )
        builder.add_edge("execute_tools", "reason")
        builder.add_edge("synthesize", END)

        return builder.compile()

    async def query(self, question: str,
                    analyst_id: str = "unknown") -> dict[str, Any]:
        """Submit a natural language query for analysis.

        Args:
            question: The analyst's question.
            analyst_id: ID of the analyst for attribution.

        Returns:
            Structured response with answer, reasoning, entities, confidence.
        """
        initial_state: AgentState = {
            "query": question,
            "analyst_id": analyst_id,
            "messages": [{"role": "user", "content": question}],
            "tool_calls_made": [],
            "entities_referenced": [],
            "documents_cited": [],
            "final_answer": "",
            "reasoning_chain": [],
            "confidence": "LOW",
            "iteration": 0,
            "max_iterations": 10,
        }

        final_state = await self._run_graph(initial_state)

        return {
            "query_id": uuid4().hex,
            "query": question,
            "analyst_id": analyst_id,
            "answer": final_state["final_answer"],
            "reasoning_chain": final_state["reasoning_chain"],
            "entities_referenced": final_state["entities_referenced"],
            "documents_cited": final_state["documents_cited"],
            "confidence": final_state["confidence"],
            "tool_calls": final_state["tool_calls_made"],
            "timestamp": datetime.utcnow().isoformat(),
        }

    async def _run_graph(self, state: AgentState) -> AgentState:
        """Execute the LangGraph state machine."""
        result = self.graph.invoke(state)
        return result

    def _reason_step(self, state: AgentState) -> AgentState:
        """Call Claude to reason about the query and decide on tool use."""
        state["iteration"] += 1

        response = self.client.messages.create(
            model=settings.reasoning_model,
            max_tokens=4096,
            system=INTELLIGENCE_ANALYST_SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=state["messages"],
        )

        # Process the response
        assistant_content = []
        has_tool_use = False

        for block in response.content:
            if block.type == "text":
                state["reasoning_chain"].append(block.text)
                assistant_content.append({
                    "type": "text",
                    "text": block.text,
                })
            elif block.type == "tool_use":
                has_tool_use = True
                assistant_content.append({
                    "type": "tool_use",
                    "id": block.id,
                    "name": block.name,
                    "input": block.input,
                })
                state["tool_calls_made"].append({
                    "tool": block.name,
                    "input": block.input,
                    "id": block.id,
                })

        state["messages"].append({
            "role": "assistant",
            "content": assistant_content,
        })

        if not has_tool_use:
            # Extract the final text as the answer
            text_parts = [
                b["text"] for b in assistant_content if b.get("type") == "text"
            ]
            state["final_answer"] = "\n".join(text_parts)

        return state

    def _should_continue(self, state: AgentState) -> str:
        """Decide whether to continue with tools or synthesize."""
        if state["iteration"] >= state["max_iterations"]:
            return "synthesize"

        last_msg = state["messages"][-1]
        if last_msg["role"] == "assistant":
            has_tools = any(
                b.get("type") == "tool_use"
                for b in last_msg.get("content", [])
            )
            if has_tools:
                return "tools"

        if state["final_answer"]:
            return "synthesize"

        return "synthesize"

    def _execute_tools_step(self, state: AgentState) -> AgentState:
        """Execute tool calls requested by Claude."""
        last_msg = state["messages"][-1]
        tool_results = []

        for block in last_msg.get("content", []):
            if block.get("type") != "tool_use":
                continue

            tool_name = block["name"]
            tool_input = block["input"]
            tool_id = block["id"]

            result = self._call_tool(tool_name, tool_input)

            # Track referenced entities and documents
            self._track_references(tool_name, tool_input, result, state)

            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_id,
                "content": result,
            })

        state["messages"].append({
            "role": "user",
            "content": tool_results,
        })

        return state

    def _synthesize_step(self, state: AgentState) -> AgentState:
        """Produce the final synthesized answer if not already set."""
        if state["final_answer"]:
            # Assess confidence based on evidence
            if state["documents_cited"] and state["entities_referenced"]:
                state["confidence"] = "HIGH"
            elif state["entities_referenced"]:
                state["confidence"] = "MEDIUM"
            else:
                state["confidence"] = "LOW"
            return state

        # If we hit max iterations without a final answer, ask Claude to wrap up
        state["messages"].append({
            "role": "user",
            "content": (
                "Please provide your final analysis based on the information "
                "gathered so far. Include your confidence assessment."
            ),
        })

        response = self.client.messages.create(
            model=settings.reasoning_model,
            max_tokens=4096,
            system=INTELLIGENCE_ANALYST_SYSTEM_PROMPT,
            messages=state["messages"],
        )

        text_parts = [b.text for b in response.content if b.type == "text"]
        state["final_answer"] = "\n".join(text_parts)

        if state["documents_cited"] and state["entities_referenced"]:
            state["confidence"] = "HIGH"
        elif state["entities_referenced"]:
            state["confidence"] = "MEDIUM"
        else:
            state["confidence"] = "LOW"

        return state

    def _call_tool(self, tool_name: str, tool_input: dict) -> str:
        """Dispatch a tool call to the appropriate method."""
        if tool_name == "search_entities":
            return self.tools.search_entities(
                query=tool_input["query"],
                entity_type=tool_input.get("entity_type"),
            )
        elif tool_name == "get_relationships":
            return self.tools.get_relationships(
                entity_id=tool_input["entity_id"],
                entity_type=tool_input["entity_type"],
                depth=tool_input.get("depth", 1),
            )
        elif tool_name == "get_document":
            return self.tools.get_document(
                document_id=tool_input["document_id"],
            )
        elif tool_name == "find_path":
            return self.tools.find_path(
                entity_a_id=tool_input["entity_a_id"],
                entity_a_type=tool_input["entity_a_type"],
                entity_b_id=tool_input["entity_b_id"],
                entity_b_type=tool_input["entity_b_type"],
            )
        elif tool_name == "summarize_subgraph":
            return self.tools.summarize_subgraph(
                entity_ids=tool_input["entity_ids"],
            )
        else:
            return json.dumps({"error": f"Unknown tool: {tool_name}"})

    def _track_references(self, tool_name: str, tool_input: dict,
                          result: str, state: AgentState) -> None:
        """Track entities and documents referenced during tool use."""
        try:
            data = json.loads(result)
        except json.JSONDecodeError:
            return

        if tool_name == "search_entities" and isinstance(data, list):
            for item in data:
                eid = item.get("id", "")
                if eid and eid not in state["entities_referenced"]:
                    state["entities_referenced"].append(eid)

        elif tool_name == "get_document":
            doc_id = tool_input.get("document_id", "")
            if doc_id and doc_id not in state["documents_cited"]:
                state["documents_cited"].append(doc_id)

        elif tool_name == "get_relationships" and isinstance(data, dict):
            for node in data.get("nodes", []):
                eid = node.get("id", "")
                if eid and eid not in state["entities_referenced"]:
                    state["entities_referenced"].append(eid)


async def summarize_with_haiku(text: str) -> str:
    """Use Claude Haiku for cheap bulk summarization.

    Args:
        text: Text to summarize.

    Returns:
        Summary string.
    """
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)
    response = client.messages.create(
        model=settings.extraction_model,
        max_tokens=1024,
        system=SUMMARIZATION_PROMPT,
        messages=[{"role": "user", "content": text}],
    )
    return response.content[0].text
