# ADR-0002: Use LangGraph as the agent runtime, not CrewAI

- **Status**: Accepted
- **Date**: 2026-05-07
- **Deciders**: Biswajit
- **Supersedes**: —
- **Superseded by**: —

## Context

DocuMentor's chat path is a fixed 5-node pipeline:
`embed_query → retrieve → rerank → confidence_gate →
generate`. There is no role negotiation, no
multi-agent debate, no dynamic task allocation. The
runtime needs to:

- Express the pipeline as code with type-checked state
  transitions.
- Short-circuit cleanly when the confidence gate trips
  (skip `generate`, return a refusal).
- Stream tokens out of the `generate` node via SSE.
- Checkpoint state for debugging and replay.
- Integrate with Langfuse for per-node tracing.

Two candidates were considered seriously:

- **LangGraph** — state-machine semantics, typed state
  object, explicit edges, first-class checkpointing,
  Langfuse integration via the LangChain callback.
- **CrewAI** — role-based multi-agent framework where
  each agent has a goal and tools and the framework
  orchestrates handoffs.

## Decision

Use **LangGraph** as the only agent runtime for v0.1.
The graph lives in `apps/api/src/agents/qa_graph.py`;
nodes live in `apps/api/src/agents/nodes/`; state is a
typed Pydantic model.

## Rationale

1. **The pipeline is a state machine, not a crew.**
   LangGraph models exactly what we have: a directed
   graph with typed state. CrewAI's role abstraction
   adds noise for a fixed pipeline.
2. **Short-circuit is first-class in LangGraph.** The
   `confidence_gate` node returns one of two next-edge
   names; the graph dispatches cleanly. With CrewAI we
   would have to express the gate as an agent
   "decision" with prompted reasoning — slower, less
   deterministic, harder to evaluate.
3. **Streaming integrates naturally.** LangGraph nodes
   can yield tokens through an async generator that
   plumbs straight into FastAPI's `EventSourceResponse`.
   CrewAI's streaming story is younger and centered on
   final-output rather than per-node token streams.
4. **Existing skill.** The operator (Biswajit) has
   shipped LangGraph systems before. Familiarity beats
   novelty when the deadline is 22 days for v0.1.
5. **Pure-function node discipline.** Each node is a
   pure function over the typed state. No module-level
   mutable state. This is what makes the cross-tenant
   isolation test trustworthy and what keeps Langfuse
   spans clean.

## Consequences

### Positive
- Pipeline is readable as a single graph definition.
- State changes are visible in Langfuse traces span by
  span.
- Adding a node (e.g., a query-rewrite step) is a
  one-edge change.
- Deterministic dispatch makes evals reproducible.

### Negative
- LangGraph's API surface is younger than CrewAI's;
  occasional version churn during pin updates.
- Multi-agent patterns (if ever needed) require
  building on top of LangGraph's primitives rather than
  using CrewAI's higher-level abstractions.

### Re-evaluation triggers
- The pipeline grows beyond 10 nodes or starts
  branching dynamically based on retrieved content.
- A real multi-agent need appears (e.g., a separate
  "researcher" agent running a different sub-pipeline
  in parallel) — and even then, prefer composing
  LangGraphs before adopting a multi-agent framework.

## Alternatives Considered

- **CrewAI** — covered above. Rejected: role
  abstraction is noise for a 5-node pipeline.
- **LlamaIndex Workflows** — competent, but a smaller
  ecosystem for tracing and debugging at the time of
  decision.
- **Bare LangChain LCEL** — rejected: works for happy
  path but the short-circuit branch (confidence gate)
  is awkward to express without graph semantics.
- **Custom asyncio orchestration** — rejected: would
  re-implement state, checkpointing, and observability
  hooks that LangGraph already provides.

## Links

- `context/spec.md` §5.2 (request lifecycle, node list)
- `context/spec.md` §6 (stack table)
- `docs/architecture.md` §2.1 (chat lifecycle diagram)
- LangGraph docs: https://langchain-ai.github.io/langgraph/
