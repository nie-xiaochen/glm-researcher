# Implementing Conditional Branching in LangGraph Agent Workflows
#### Date: 16/12/2026

## Introduction
Implementing conditional branching in LangGraph agent workflows is essential for building dynamic, responsive AI systems capable of navigating complex decision trees. Rather than following a static sequence of execution, conditional routing allows an agent to adapt its path based on the evolving state, enabling sophisticated behaviors like iterative reasoning, self-correction, and intent-based task delegation. The foundational mechanism for this adaptability relies on separating the classification of an intent from the actual routing decision, a design principle that prevents the fragile coupling of decision vocabulary with graph topology ([Educative.io, 2026](https://www.educative.io/courses/langgraph-from-langchain-user-to-langgraph-agent-builder/conditional-routing-patterns?preview=true)). LangGraph facilitates this branching primarily through the `add_conditional_edges()` API, which decouples routing logic from node naming via path maps, and the newer `Command` object, which unifies state updates and routing for tightly coupled decisions ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions); [Mahmoud Hosseini, 2026](https://mahmoudhosseini.com/training/edges-in-langgraph)). Furthermore, conditional edges are not limited to forward branching; they are instrumental in creating cyclic patterns fundamental to agentic behavior, provided that explicit exit conditions are established to prevent indefinite execution ([Grasp, 2026](https://paths.grasp.study/courses/b76ccd23-35c2-45e0-8109-60991575adfa/modules/29d2db8b-9c33-43e1-9a36-2beed200889b/lessons/926cb23b-14f8-4c3d-a150-50288600ab69); [TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). As workflows scale, managing routing reliability becomes critical, necessitating exhaustive path mapping, safe default fallbacks, and performance-conscious choices between rule-based and LLM-based routing to ensure both robustness and efficiency ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions); [Brain Drip, 2026](https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching)).

## Table of Contents
- Conditional Branching Mechanics and Routing Patterns in LangGraph
  - The Two-Part Routing Model: Classifier and Router Separation
  - add_conditional_edges() API Mechanics and Path Map Configuration
  - Command Object: Unified State Update and Routing
  - Cyclic Routing Patterns and Loop Control
  - Fallback Chains, Confidence Overrides, and Safe Default Routing

## Conditional Branching Mechanics and Routing Patterns in LangGraph

### The Two-Part Routing Model: Classifier and Router Separation

A foundational design principle in LangGraph conditional routing is the separation of the classification decision from the routing translation. Rather than embedding a long chain of `if/elif` statements that directly return node names, a well-structured LangGraph workflow splits routing into two distinct components: a classifier node that writes an intent label to state, and a routing function that translates that label into a destination node name using a mapping dictionary ([Educative.io, 2026](https://www.educative.io/courses/langgraph-from-langchain-user-to-agent-builder/conditional-routing-patterns?preview=true)). This separation is critical because it prevents the most common failure mode in multi-branch graphs: the conflation of decision vocabulary with graph topology.

When routes are added incrementally over time, a routing function that directly returns node names tends to accumulate fragile coupling. Renaming a node requires finding and updating every string that references it across the routing logic. Node names and intent labels become mixed together in the same place, and there is no obvious location to add a safe default when none of the known routes match ([Educative.io, 2026](https://www.educative.io/courses/langgraph-from-langchain-user-to-agent-builder/conditional-routing-patterns?preview=true)). The two-part model resolves these issues by introducing an indirection layer: the classifier writes semantic labels such as `approved`, `needs_evidence`, or `stop`, while the mapping dictionary translates those labels to actual node names. This means renaming a node only requires updating the mapping dictionary, not the routing function itself ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)).

The routing contract that emerges from this pattern stipulates that a route function should read a small, documented subset of state and return one of a closed set of destinations. Model parsing, network calls, and side effects should remain in nodes; a route should be deterministic enough to test with tiny state fixtures ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). This discipline makes routing functions independently testable without needing to compile or invoke the full graph. A unit test can simply pass a dictionary representing state to the routing function and assert the returned label matches expectations ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)).

| Aspect | Coupled Routing (Anti-pattern) | Two-Part Routing (Pattern) |
|---|---|---|
| Label-to-node binding | Hard-coded in `if/elif` chain | Mapping dictionary |
| Node rename impact | Search and update all string references | Update mapping dictionary only |
| Default/fallback handling | No obvious location | Explicit fallback key in mapping |
| Testability | Requires graph compilation | Pure function, test with dict input |
| Classifier responsibility | Mixed with routing logic | Writes label to state only |

### add_conditional_edges() API Mechanics and Path Map Configuration

The `add_conditional_edges()` method is the primary API for implementing conditional branching in LangGraph. It accepts three parameters: a source node (the node the edge leaves from), a routing function (which reads state and returns a string representing the next node name), and an optional path map that links return values to actual target nodes ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions); [The Neural Base, 2026](https://theneuralbase.com/langgraph/learn/beginner/add-conditional-edges-routing-based-on-state)).

When the source node completes execution, LangGraph calls the routing function with the updated state, retrieves the returned string, and follows the corresponding edge. If a path map is provided, the returned string is treated as a key in the mapping dictionary, and the associated value becomes the actual destination node. If no path map is provided, the returned string is used directly as the node name ([Mahmoud Hosseini, 2026](https://mahmoudhosseini.com/training/edges-in-langgraph)).

The path map provides a critical decoupling benefit: it separates the routing logic from node naming. For example, a router might return `"auto"`, `"human"`, or `"end"`, while the path map translates these to `"auto_reply"`, `"human_review"`, and the `END` sentinel respectively ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)). This means the routing function's vocabulary remains stable even as node names evolve.

A key runtime constraint is that if the routing function returns a value not present in the path map, LangGraph raises a `ValueError` (or `KeyError` depending on the version) at runtime when it attempts to follow an edge that does not exist in the mapping ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions); [The Neural Base, 2026](https://theneuralbase.com/langgraph/learn/beginner/add-conditional-edges-routing-based-on-state)). The fix is to add the missing return value as a key in the mapping dictionary, not to change the routing function itself. This makes exhaustive mapping a mandatory requirement: every possible router return value must map to a node ([Brain Drip, 2026](https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching)).

An important structural constraint is that a node can have at most one outgoing conditional edge. If multiple conditions need to be checked, they must be folded into a single routing function with nested `if/elif` logic rather than wiring multiple conditional edges from the same source node ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)). However, a node can have both static edges and conditional edges simultaneously, and the two types can be mixed within the same graph ([Mahmoud Hosseini, 2026](https://mahmoudhosseini.com/training/edges-in-langgraph)).

The routing function can also return the `END` sentinel imported from `langgraph.graph` to halt execution immediately. This enables "exit early" logic where the graph terminates without visiting additional nodes ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)). Conditional edges can also be wired from the `START` node, allowing the very first routing decision to branch before any processing node executes ([Mahmoud Hosseini, 2026](https://mahmoudhosseini.com/training/edges-in-langgraph)).

### Command Object: Unified State Update and Routing

The `Command` object, introduced in newer versions of LangGraph, provides an alternative mechanism for conditional routing that combines state updates and routing decisions in a single return value from a node. Rather than separating the routing logic into a dedicated function paired with `add_conditional_edges()`, a node can return a `Command` that specifies both an `update` dictionary (for state mutation) and a `goto` field (for the next destination) ([Mahmoud Hosseini, 2026](https://mahmoudhosseini.com/training/edges-in-langgraph); [MCP Servers, 2026](https://mcpservers.org/zh-CN/agent-skills/langchain-ai/skills-benchmarks/langgraph-fundamentals)).

The `Command` approach is particularly suited to scenarios where the routing decision and the state update are tightly coupled. For instance, a moderation node that flags content might naturally need to set a `risk` field to `"high"` while simultaneously routing to a manual review queue. With `add_conditional_edges()`, this would require the node to write the risk level to state, then a separate routing function to read that risk level and decide the destination. With `Command`, both operations happen in one return statement ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)):

```python
def inspect_text(state: ModerationState) -> Command[Literal["queue_manual_review", "publish"]]:
    flagged = "password" in state["text"].lower()
    if flagged:
        return Command(update={"risk": "high"}, goto="queue_manual_review")
    return Command(update={"risk": "low"}, goto="publish")
```

In Python, the return type annotation `Command[Literal["node_b", "node_c"]]` declares the valid `goto` destinations, providing static type checking. In TypeScript, the equivalent is passing `{ ends: ["node_a", "node_b"] }` as the third argument to `addNode` ([MCP Servers, 2026](https://mcpservers.org/zh-CN/agent-skills/langchain-ai/skills-benchmarks/langgraph-fundamentals)).

A critical interaction to understand is that `Command` only adds dynamic edges; static edges defined with `add_edge()` still execute. If a node returns `Command(goto="node_c")` and a static edge `graph.add_edge("node_a", "node_b")` also exists, both `node_b` and `node_c` will run. This can lead to unintended parallel execution if not carefully managed ([MCP Servers, 2026](https://mcpservers.org/zh-CN/agent-skills/langchain-ai/skills-benchmarks/langgraph-fundamentals)).

| Feature | `add_conditional_edges()` | `Command` |
|---|---|---|
| Routing definition location | Separate routing function | Inside the node itself |
| State update capability | Not recommended (routing functions should be pure) | Yes, via `update` field |
| Decoupling of routing from logic | High (separate function, testable independently) | Low (routing embedded in node) |
| Best for | Large branch tables, product-level routing decisions | Tightly coupled update+route decisions |
| Type safety | Path map at graph construction | `Literal` type annotation on return |
| Interaction with static edges | Conditional edge replaces static from source | Both Command and static edges execute |

The choice between these two approaches should be guided by readability and testability. `add_conditional_edges()` emphasizes explicit routing logic that can be tested in isolation, while `Command` emphasizes conciseness when the node itself is the decision boundary ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). For larger branch tables, a separate router function remains clearer; for simple two-way decisions where the state update and routing are inseparable, `Command` reduces ceremony ([BestHub, 2026](https://www.besthub.dev/articles/langgraph-1-0-quick-guide-part-2-conditional-edges-memory-and-human-in-the-loop-83bd47add1f6)).

### Cyclic Routing Patterns and Loop Control

Conditional edges in LangGraph are not limited to forward branching; they can also route back to a previous node, creating cycles. This capability is fundamental to agentic behavior, enabling iterative processing, self-correction, retry logic, and multi-step reasoning ([Grasp, 2026](https://paths.grasp.study/courses/b76ccd23-35c2-45e0-8109-60991575adfa/modules/29d2db8b-9c33-43e1-9a36-2beed200889b/lessons/926cb23b-14f8-4c3d-a150-50288600ab69)). A cycle is formed when a conditional edge routes back to a previous node, often combined with a normal edge to close the loop. For example, a chatbot node can conditionally branch to a tools node or to `__end__`, and after the tools node runs, the flow loops back to the chatbot, creating a cycle for continuous interaction and tool use ([Grasp, 2026](https://paths.grasp.study/courses/b76ccd23-35c2-45e0-8109-60991575adfa/modules/29d2db8b-9c33-43e1-9a36-2beed200889b/lessons/926cb23b-14f8-4c3d-a150-50288600ab69)).

A critical design requirement for any cyclic graph is the presence of explicit exit conditions and exhaustion behavior. Without these, a loop can run indefinitely, consuming resources without making progress. Common exit strategies include: a maximum iteration counter stored in state, a quality threshold evaluated by a dedicated evaluation node, or a confidence score that must exceed a minimum before the loop terminates ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). In a retrieval workflow, for example, the evaluation node acts as a business-control boundary, determining whether the cost of another iteration is worth paying based on the quality of evidence gathered so far ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)).

The loop counter itself should typically be updated in the node that completes one iteration, or in an evaluation node that decides whether another pass is warranted. The routing function then reads this counter alongside other state fields to make its decision ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). When retries are exhausted, the cleanest failure path depends on business context: a human review node for high-risk scenarios, or a structured failure summary for lower-stakes workflows ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)).

### Fallback Chains, Confidence Overrides, and Safe Default Routing

Every conditional routing system must handle the case where no known route matches the classifier's output. Without a fallback path, the graph either raises a runtime error (when the returned value is not in the path map) or gets stuck in an undefined state. The two-part routing model provides a natural location for fallback handling through the mapping dictionary and the routing function's default case ([Educative.io, 2026](https://www.educative.io/courses/langgraph-from-langchain-user-to-agent-builder/conditional-routing-patterns?preview=true)).

A confidence override mechanism adds another layer of safety. Even when a classifier produces a label with high confidence, certain conditions should override that label. For example, if a user's input contains urgent keywords, the routing function might override a low-priority classification and route directly to an escalation handler. Conversely, if the classifier's confidence score falls below a threshold, the routing function can redirect to a fallback handler regardless of the assigned label ([Educative.io, 2026](https://www.educative.io/courses/langgraph-from-langchain-user-to-agent-builder/conditional-routing-patterns?preview=true)).

The requirement for exhaustive mapping means that every router needs an `else` clause. This is not merely a best practice; it is a runtime necessity. If a routing function can return a value that is not present in the path map, the graph will crash at runtime ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)). For LLM-based routing, this is especially important because model outputs can be unpredictable. The recommended approach is to always clean model-generated text (stripping whitespace, normalizing case) and to add a fallback key in the mapping dictionary that catches any unexpected return value ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)).

From a performance perspective, router functions should execute in under 100 milliseconds, using heuristic checks before falling back to LLM-based routing. LLM-based routing adds 500–1500 milliseconds and 200–500 tokens per routing decision, making it significantly more expensive than rule-based routing ([Brain Drip, 2026](https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching)). This cost profile means that deterministic routing should be preferred whenever the decision can be made from state values alone, reserving LLM-based routing for cases where language understanding is genuinely part of the decision ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)).

| Routing Type | Latency | Token Cost | Use Case |
|---|---|---|---|
| Rule-based (heuristic) | <100ms | 0 | Keyword matching, category fields, counters |
| LLM-based | 500–1500ms | 200–500 tokens | Intent classification, semantic understanding |
| Hybrid (heuristic first, LLM fallback) | <100ms for common cases | 0 for common cases | Production systems needing both speed and coverage |

Branching depth should be limited to 2–3 levels; deeper nesting becomes difficult to test and debug ([Brain Drip, 2026](https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching)). If 90% of inputs follow the same path, the branching logic for the remaining 10% should be simple fallbacks rather than an elaborate routing tree. Profiling the actual input distribution before adding branches prevents unnecessary complexity ([Brain Drip, 2026](https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching)). Route change reviews should compare coverage before and after any modification, saving state fixtures, chosen labels, next nodes, and stop outcomes so that a refactor cannot silently redirect important cases ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)).

## Conclusion
Effective implementation of conditional branching in LangGraph requires a deliberate balance between structural decoupling and operational safety. The two-part routing model—separating a classifier that writes semantic labels from a deterministic router that maps those labels to destination nodes—emerges as a critical pattern for maintaining testability and reducing fragility as graphs grow in complexity ([Educative.io, 2026](https://www.educative.io/courses/langgraph-from-langchain-user-to-langgraph-agent-builder/conditional-routing-patterns?preview=true); [TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). While the `add_conditional_edges()` API excels in scenarios demanding high decoupling and independent testability, the `Command` object offers a concise alternative for nodes where state mutation and routing are inextricably linked, though developers must carefully manage its interaction with static edges to avoid unintended parallel execution ([MCP Servers, 2026](https://mcpservers.org/zh-CN/agent-skills/langchain-ai/skills-benchmarks/langgraph-fundamentals); [TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). Cyclic routing patterns require explicit exit conditions and exhaustion behaviors to prevent indefinite execution ([TutorialsLogic, 2026](https://www.tutorialslogic.com/langgraph/conditional-workflows)). Ultimately, the reliability of any conditional workflow hinges on exhaustive path mapping and robust fallback handling; returning a value not present in the path map will cause a runtime error, such as a ValueError or KeyError, crashing the graph ([MachineLearningPlus, 2026](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)). By adhering to these structural constraints, prioritizing rule-based routing for deterministic decisions to minimize latency and token cost, and limiting branching depth, developers can construct agent workflows that are both highly dynamic and resilient in production environments ([Brain Drip, 2026](https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching)).

## Visualizations
```mermaid
flowchart TD
    subgraph AntiPattern["❌ Coupled Routing — Anti-pattern"]
        direction TB
        AP_Classifier["Classifier + Router\n(mixed in if/elif chain)"]
        AP_Classifier -->|"return 'node_a'"| AP_A["Node A"]
        AP_Classifier -->|"return 'node_b'"| AP_B["Node B"]
        AP_Classifier -.->|"unknown return"| AP_Crash["⚠️ ValueError / KeyError"]
        style AP_Crash fill:#ff6b6b,color:#fff
    end

    subgraph TwoPart["✅ Two-Part Routing — Recommended Pattern"]
        direction TB
        Classifier["🔍 Classifier Node\nWrites intent label to state"] --> State[("📋 State\nintent: 'approved'")]
        State --> Router["🔀 Routing Function\nPure, deterministic, testable"]
        Router -->|"key lookup"| PathMap["📖 Mapping Dictionary"]
        PathMap -->|"approved →"| NodeA["auto_reply"]
        PathMap -->|"needs_evidence →"| NodeB["human_review"]
        PathMap -->|"stop →"| EndNode[("END")]
        PathMap -->|"_default →"| Fallback["fallback_handler"]
        style Fallback fill:#4ecdc4,color:#fff
        style PathMap fill:#ffe66d,color:#333
    end

    subgraph CommandObj["⚡ Command Object — Tightly Coupled Alternative"]
        direction TB
        CmdNode["Node Function\n(e.g., inspect_text)"] --> CmdCheck{"Flagged?"}
        CmdCheck -->|"Yes"| CmdHigh["Command(\nupdate={risk: high},\ngoto=queue_manual_review)"]
        CmdCheck -->|"No"| CmdLow["Command(\nupdate={risk: low},\ngoto=publish)"]
        CmdHigh --> ManualReview["queue_manual_review"]
        CmdLow --> Publish["publish"]
        style CmdHigh fill:#a78bfa,color:#fff
        style CmdLow fill:#a78bfa,color:#fff
    end

    subgraph Cyclic["🔄 Cyclic Routing — Agentic Loops"]
        direction TB
        ChatNode["Chatbot Node"] -->|"needs tools"| ToolsNode["Tools Node"]
        ToolsNode -->|"loop back"| ChatNode
        ChatNode -->|"done"| CycleEnd[("END")]
        ChatNode -.->|"max iterations\nexceeded"| HumanReview["Human Review / Fallback"]
        style HumanReview fill:#4ecdc4,color:#fff
    end

    TwoPart -.->|"Best for: large branch tables,\nproduct-level routing"| Note1["Decoupled, testable, safe defaults"]
    CommandObj -.->|"Best for: simple 2-way decisions\nwith coupled state+route"| Note2["Concise, type-safe"]
    Cyclic -.->|"Requires: explicit exit conditions\n& exhaustion behavior"| Note3["Iterative, self-correcting"]
```

This diagram visualizes the four core architectural patterns from the research:

1. **Anti-pattern** — coupled `if/elif` routing that crashes on unknown returns
2. **Two-Part Routing** — the recommended pattern with classifier/router separation, mapping dictionary indirection, and explicit fallback handling
3. **Command Object** — the alternative for tightly coupled state-update + routing decisions
4. **Cyclic Routing** — loop patterns for agentic behavior with mandatory exit conditions

## References
- Educative.io, 2026, Conditional Routing Patterns [https://www.educative.io/courses/langgraph-from-langchain-user-to-langgraph-agent-builder/conditional-routing-patterns?preview=true](https://www.educative.io/courses/langgraph-from-langchain-user-to-langgraph-agent-builder/conditional-routing-patterns?preview=true)
- TutorialsLogic, 2026, Conditional Workflows [https://www.tutorialslogic.com/langgraph/conditional-workflows](https://www.tutorialslogic.com/langgraph/conditional-workflows)
- MachineLearningPlus, 2026, LangGraph Conditional Edges Routing Decisions [https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions](https://machinelearningplus.com/gen-ai/langgraph-conditional-edges-routing-decisions)
- The Neural Base, 2026, Add Conditional Edges Routing Based on State [https://theneuralbase.com/langgraph/learn/beginner/add-conditional-edges-routing-based-on-state](https://theneuralbase.com/langgraph/learn/beginner/add-conditional-edges-routing-based-on-state)
- Mahmoud Hosseini, 2026, Edges in LangGraph [https://mahmoudhosseini.com/training/edges-in-langgraph](https://mahmoudhosseini.com/training/edges-in-langgraph)
- Brain Drip, 2026, Skill Orchestration Patterns: Conditional Branching [https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching](https://braindrip.blog/courses/multi-skill-agent/06-skill-orchestration-patterns/conditional-branching)
- MCP Servers, 2026, LangGraph Fundamentals [https://mcpservers.org/zh-CN/agent-skills/langchain-ai/skills-benchmarks/langgraph-fundamentals](https://mcpservers.org/zh-CN/agent-skills/langchain-ai/skills-benchmarks/langgraph-fundamentals)
- Grasp, 2026, Cyclic Routing Patterns [https://paths.grasp.study/courses/b76ccd23-35c2-45e0-8109-60991575adfa/modules/29d2db8b-9c33-43e1-9a36-2beed200889b/lessons/926cb23b-14f8-4c3d-a150-50288600ab69](https://paths.grasp.study/courses/b76ccd23-35c2-45e0-8109-60991575adfa/modules/29d2db8b-9c33-43e1-9a36-2beed200889b/lessons/926cb23b-14f8-4c3d-a150-50288600ab69)
- BestHub, 2026, LangGraph 1.0 Quick Guide Part 2 [https://www.besthub.dev/articles/langgraph-1-0-quick-guide-part-2-conditional-edges-memory-and-human-in-the-loop-83bd47add1f6](https://www.besthub.dev/articles/langgraph-1-0-quick-guide-part-2-conditional-edges-memory-and-human-in-the-loop-83bd47add1f6)
