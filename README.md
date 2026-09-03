# Veriflow

**Provenance-native infrastructure for multi-agent systems.**

Veriflow is an open-source framework for building and instrumenting multi-agent systems with first-class execution structure, information lineage, and provenance.

Most agent frameworks make it easy to see **what executed**: which agent ran, which tool was called, what message was sent, and what happened next. Veriflow is designed to also make it possible to understand **where information came from, how it moved through the system, how it was transformed, and which downstream outputs depended on it**.

Veriflow can be used as a native multi-agent runtime or as an instrumentation and provenance layer for existing agent frameworks.

---

## Why Veriflow?

A normal multi-agent execution trace might look like:

```text
Search Tool → Researcher → Reviewer → Writer
```

That tells you the execution path.

Veriflow is designed to expose the information lineage behind that path:

```text
SearchResult #17
      │
      └─ consumed_by Researcher
              │
              └─ derived Finding #27
                      │
                      └─ forwarded via Handoff #31
                              │
                              └─ consumed_by Reviewer
                                      │
                                      └─ derived Claim #38
                                              │
                                              └─ contributes_to Final #51
```

This makes questions like these directly queryable:

- Where did this final claim originate?
- Which agents consumed information from this tool result?
- What downstream outputs depend on this memory entry?
- How did a piece of information change as it moved between agents?
- Which sources contributed to a final decision?
- Where are the information bottlenecks in this multi-agent system?

---

## Core Idea

Veriflow treats **information provenance as a runtime primitive**, not something reconstructed from logs after execution.

The framework models both:

### Execution

```text
Agent A → Tool → Agent A → Agent B → Agent C
```

### Information Flow

```text
Tool Result
    │
    ▼
Artifact
    │
    ├── consumed_by Agent A
    │
    ▼
Derived Artifact
    │
    ├── forwarded_to Agent B
    │
    ▼
Memory Entry
    │
    ├── read_by Agent C
    │
    ▼
Final Output
```

Together, these form a queryable provenance graph describing both **what executed** and **how information propagated through the execution**.

---

## Operating Modes

Veriflow is designed to support two modes.

### Native Runtime

Build the multi-agent system directly with Veriflow.

```python
flow = Flow("research_pipeline")

flow.agent("researcher", researcher)
flow.agent("reviewer", reviewer)
flow.agent("writer", writer)

flow.connect("researcher", "reviewer")
flow.connect("reviewer", "writer")

result = flow.run(task)
```

Because Veriflow controls the runtime, native applications can expose the richest provenance:

- agent execution
- model calls
- tool calls and results
- structured handoffs
- memory reads and writes
- artifact creation and consumption
- information derivation
- final-output lineage

### Framework Instrumentation

Existing applications should not need to be rewritten just to use Veriflow.

The long-term integration model is:

```text
                    Veriflow
                       │
                Provenance Model
                       │
          ┌────────────┼────────────┐
          │            │            │
       Native       LangGraph     CrewAI
       Runtime       Adapter       Adapter
```

Conceptually:

```python
from veriflow.integrations.langgraph import instrument

graph = instrument(existing_graph)

result = graph.invoke(...)
```

Adapters translate events exposed by the underlying framework into Veriflow's trace and provenance representation.

Native execution provides the strongest provenance guarantees. Adapter fidelity depends on what the underlying framework exposes.

---

## Core Abstractions

Veriflow is centered around seven primary abstractions:

```text
Flow
Agent
Tool
Handoff
Memory
Artifact
Trace
```

### Flow

A `Flow` defines the structure of a multi-agent system.

```python
flow = Flow("research_pipeline")

flow.agent("researcher", researcher)
flow.agent("reviewer", reviewer)
flow.agent("writer", writer)

flow.connect("researcher", "reviewer")
flow.connect("reviewer", "writer")
```

Flows can support:

- sequential execution
- branching
- joins
- conditional routing
- bounded cycles
- coordinator-worker patterns
- peer communication
- fan-out and fan-in

Cycles are explicit and bounded:

```python
flow.loop(
    "reviewer",
    "researcher",
    max_iterations=3,
    condition=NeedsRevision,
)
```

The runtime validates execution structure before and during a run.

---

### Agent

An `Agent` defines an execution participant.

```python
researcher = Agent(
    name="researcher",
    model="...",
    instructions="...",
    tools=[Search, ReadPage],
    memory=[research_memory],
)
```

Agents can define:

- identity
- model backend
- instructions
- tools
- capabilities
- memory permissions
- execution configuration

Each agent executes with an explicit context rather than implicitly sharing the complete history of every other agent.

---

### Tool

Tools use a standard interface:

```python
class Search(Tool):
    def execute(self, query):
        ...
```

A tool can expose:

```text
name
input schema
output schema
side-effect metadata
```

Tool calls and results automatically become part of the execution trace and provenance graph.

```text
Agent
  │
  │ calls
  ▼
Search Tool
  │
  │ produces
  ▼
Artifact #12
```

---

### Handoff

Inter-agent communication is explicit.

```python
Handoff(
    destination="reviewer",
    summary="...",
    findings=[...],
    references=[...],
)
```

A handoff records:

- sender
- receiver
- payload
- referenced artifacts
- timestamp
- parent execution

Structured handoffs allow provenance to survive agent boundaries instead of disappearing into arbitrary message history.

---

### Memory

Memory has explicit scope and access rules.

```python
research_memory = Memory(
    name="research_memory",
    scope="shared",
)

research_memory.allow_read("writer")
research_memory.allow_write("researcher")
```

Potential scopes include:

```text
agent
group
flow
shared
```

Reads and writes participate in lineage:

```text
Artifact #17
      │
      │ written_to
      ▼
Memory Entry #22
      │
      │ read_by
      ▼
Agent B
```

This allows information to remain traceable even when it persists beyond a direct agent-to-agent handoff.

---

## Artifact: The Provenance Primitive

`Artifact` is the central information abstraction in Veriflow.

An artifact represents a trackable unit of information.

```python
Artifact(
    id="art_192",
    type="finding",
    value="Revenue increased 23%",
    source=...,
    derived_from=[...],
    metadata={...},
)
```

Artifacts may represent:

- tool results
- retrieved documents
- agent findings
- structured claims
- handoff content
- memory entries
- decisions
- final outputs

Many artifacts can be created automatically by the runtime rather than manually by the application developer.

---

## Provenance Model

Veriflow maintains two related structures.

### Execution Graph

The execution graph describes runtime activity.

```text
Agent A
   │
   ▼
Tool
   │
   ▼
Agent A
   │
   ▼
Agent B
```

### Information Graph

The information graph describes how artifacts move and transform.

```text
Artifact #1
    │
    │ derived_into
    ▼
Artifact #2
    │
    │ forwarded_as
    ▼
Artifact #3
    │
    │ contributes_to
    ▼
Artifact #4
```

The two graphs are connected:

```text
             Agent A
                │
             consumes
                │
                ▼
Artifact #1 ───────────► Artifact #2
                             ▲
                             │ produces
                             │
                          Agent A
```

This combined representation allows execution and information flow to be analyzed together.

---

## Provenance Relationships

The initial provenance vocabulary should remain intentionally small.

Core relationships include:

```text
produced_by
consumed_by
derived_from
forwarded_as
written_to
read_from
depends_on
```

Additional relationships can be introduced as the provenance model matures.

---

## Trace Model

Every run automatically produces a structured trace.

```python
result = flow.run(task)

trace = result.trace
```

Core events include:

```text
RUN_START

AGENT_START
AGENT_END

MODEL_CALL
MODEL_RESULT

TOOL_CALL
TOOL_RESULT

HANDOFF_SEND
HANDOFF_RECEIVE

MEMORY_READ
MEMORY_WRITE

ARTIFACT_CREATE
ARTIFACT_CONSUME

RUN_END

ERROR
```

A trace event can follow a compact schema:

```python
TraceEvent(
    event_id,
    run_id,
    timestamp,
    event_type,
    actor,
    target,
    input_refs,
    output_refs,
    parent_event,
    metadata,
)
```

The trace schema should remain stable and relatively simple. Rich semantics live primarily in relationships between events and artifacts.

---

## Querying Provenance

The query API is a first-class part of Veriflow.

Basic inspection:

```python
trace.events()
trace.agents()
trace.tools()
trace.artifacts()
```

Lineage inspection:

```python
trace.provenance(final_output)
```

Example result:

```text
Final Answer #91
    │
    ├── Claim #72
    │     └── Finding #51
    │           └── SearchResult #14
    │
    └── Claim #81
          └── MemoryEntry #44
                └── ToolResult #19
```

Additional queries can include:

```python
trace.sources(artifact)
trace.consumers(artifact)

trace.ancestors(artifact)
trace.descendants(artifact)

trace.agent_inputs("reviewer")
trace.agent_outputs("reviewer")

trace.memory_lineage(memory_id)
```

The goal is to make information-flow questions directly expressible through the API rather than requiring developers to manually reconstruct them from logs.

---

## Export

Veriflow should make execution data easy to use outside the framework.

```python
trace.to_json()
trace.to_jsonl()

trace.to_dataframe()

trace.to_networkx()

trace.to_otel()
```

Research-oriented graph exports can be added as optional integrations:

```python
trace.to_pyg()
```

The core framework should not require graph-learning libraries.

---

## Runtime Hooks

Veriflow exposes hooks around important runtime boundaries.

For example:

```python
@flow.on("tool_result")
def observer(event):
    ...
```

or:

```python
flow.use(MyObserver())
```

Hooks can be exposed around:

```text
model calls
tool calls
tool results
handoffs
memory operations
agent transitions
artifact creation
```

This allows external packages to build:

- evaluators
- custom metrics
- experiment tooling
- fault injectors
- provenance processors
- visualizations
- dataset generators
- security tooling

without modifying Veriflow's runtime.

---

## Research Use

Veriflow is intended to provide a reusable execution and data substrate for multi-agent systems research.

For example, a researcher studying communication topology could compare:

```text
CENTRALIZED

A ──► Coordinator ◄── B
          ▲
          │
          C


DECENTRALIZED

A ◄────► B
▲        ▲
│        │
└──► C ◄─┘
```

Veriflow executes both systems and produces provenance graphs.

The researcher can then analyze properties such as:

```text
information propagation depth
source diversity
agent information centrality
handoff frequency
memory reuse
provenance depth
communication overhead
information bottlenecks
```

Using standard graph tooling:

```python
G = trace.to_networkx()

my_metric(G)
```

Veriflow provides the runtime, provenance, and export layer. The research methodology remains external.

---

## Developer and Enterprise Use

Consider a multi-agent support system:

```text
Customer
   │
   ▼
Support Agent
   │
   ├────► Account Agent
   │
   ├────► Billing Agent
   │
   └────► Policy Agent
                 │
                 ▼
            Action Agent
```

Suppose the Action Agent issues an incorrect refund.

Instead of inspecting disconnected logs, a developer can inspect the lineage of the decision:

```text
Refund $4,000
      ▲
      │ derived from
Policy Decision #72
      ▲
      │
Billing Finding #61
      ▲
      │
Memory Entry #39
      ▲
      │
Account Result #24
```

This makes Veriflow useful for:

- debugging
- auditability
- execution understanding
- provenance
- explainability
- dependency analysis

---

## Scope

Veriflow is focused on:

```text
multi-agent execution
structured communication
capability boundaries
memory access
structured tracing
information provenance
lineage queries
graph export
runtime instrumentation
framework adapters
extension hooks
```

It is intentionally **not** a security enforcement platform or an opinionated experimental methodology.

The core should not contain:

```text
perturbation libraries
paired execution systems
GNN/TGN detectors
security classifiers
risk scoring
threat detection
ALLOW/WARN/BLOCK enforcement
enterprise security policies
SIEM functionality
SOC dashboards
```

Those capabilities can be implemented by independent packages using Veriflow's runtime hooks and trace model.

---

## Repository Structure

A mature repository could be organized approximately as:

```text
veriflow/
│
├── runtime/
│   ├── flow.py
│   ├── agent.py
│   ├── runner.py
│   ├── scheduler.py
│   ├── tool.py
│   ├── handoff.py
│   ├── memory.py
│   └── capability.py
│
├── provenance/
│   ├── artifact.py
│   ├── graph.py
│   ├── edge.py
│   └── lineage.py
│
├── trace/
│   ├── event.py
│   ├── trace.py
│   ├── collector.py
│   └── query.py
│
├── backends/
│   ├── base.py
│   ├── openai.py
│   ├── anthropic.py
│   └── mock.py
│
├── integrations/
│   ├── otel/
│   ├── langgraph/
│   └── crewai/
│
├── export/
│   ├── json.py
│   ├── dataframe.py
│   └── networkx.py
│
└── cli.py
```

This represents the intended logical architecture, not the minimum initial implementation.

---

## Roadmap

### Phase 1: Execution Core

Implement:

```text
Agent
Flow
Tool
Handoff
basic Memory
LLM backend
runner
bounded loops
```

The first milestone is a reliable native execution API:

```python
result = flow.run(task)
```

### Phase 2: Universal Tracing

Implement:

```text
TraceEvent
event IDs
run IDs
causal execution relationships
tool events
model events
handoff events
memory events
```

Every meaningful runtime action should generate a structured event.

### Phase 3: Provenance

Implement:

```text
Artifact
produced_by
consumed_by
derived_from
forwarded_as
memory lineage
output lineage
```

The critical API becomes:

```python
trace.provenance(output)
```

### Phase 4: Research Usability

Add:

```text
JSONL export
DataFrame export
NetworkX export
run metadata
mock backend
deterministic testing
documentation
```

### Phase 5: Developer Usability

Provide polished examples:

```text
research pipeline
code review system
coordinator-worker system
support workflow
```

A developer should be able to build and inspect a basic multi-agent system within minutes.

### Phase 6: Framework Adapters

Add:

```text
OpenTelemetry
LangGraph
CrewAI
additional frameworks
```

Adapters should map external execution telemetry into Veriflow's common provenance representation.

---

## Success Criteria

### Researchers

> Can a researcher implement a new multi-agent systems study using Veriflow without modifying the framework itself?

### Developers

> When a multi-agent application produces a bad result, can Veriflow show where the relevant information originated and how it reached that result?

### Extensibility

> Can independent tools consume Veriflow traces and runtime events without requiring domain-specific logic inside Veriflow?

### Differentiation

> Can Veriflow answer useful information-lineage questions that are difficult to answer from ordinary execution traces alone?

That final question is the core test for the project.

---

## Project Direction

Veriflow is not intended to win by recreating every feature of established agent orchestration frameworks.

Its reason for existing is narrower:

> **Make information flow through multi-agent systems structurally observable, queryable, and reusable.**

Build natively with Veriflow when provenance is a core requirement, or instrument an existing agent system when replacing the orchestration stack is unnecessary.
