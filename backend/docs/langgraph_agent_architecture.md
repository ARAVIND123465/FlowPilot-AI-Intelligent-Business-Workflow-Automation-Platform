# FlowPilot AI — LangGraph Business Agent Architecture

This document records the compiled LangGraph `StateGraph` (`flowpilot_business_agent`) generated directly via `compiled_graph.get_graph().draw_mermaid()`.

## Compiled Graph Diagram

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	input_validation(input_validation)
	intent_classification(intent_classification)
	tool_discovery(tool_discovery)
	reasoning(reasoning)
	tool_selection(tool_selection)
	tool_validation(tool_validation)
	approval(approval)
	execution(execution)
	clarification(clarification)
	business_assistance(business_assistance)
	unsupported_request(unsupported_request)
	response(response)
	error_handling(error_handling)
	__end__([<p>__end__</p>]):::last
	__start__ --> input_validation;
	approval --> response;
	business_assistance --> response;
	clarification --> response;
	execution -.-> error_handling;
	execution -.-> reasoning;
	execution -.-> response;
	input_validation -.-> error_handling;
	input_validation -.-> intent_classification;
	intent_classification -.-> business_assistance;
	intent_classification -.-> clarification;
	intent_classification -.-> error_handling;
	intent_classification -.-> tool_discovery;
	intent_classification -.-> unsupported_request;
	reasoning -.-> clarification;
	reasoning -.-> error_handling;
	reasoning -.-> response;
	reasoning -.-> tool_selection;
	tool_discovery -.-> clarification;
	tool_discovery -.-> error_handling;
	tool_discovery -.-> reasoning;
	tool_selection -.-> clarification;
	tool_selection -.-> error_handling;
	tool_selection -.-> response;
	tool_selection -.-> tool_validation;
	tool_validation -.-> approval;
	tool_validation -.-> clarification;
	tool_validation -.-> error_handling;
	tool_validation -.-> execution;
	tool_validation -.-> response;
	unsupported_request --> response;
	error_handling --> __end__;
	response --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc
```

## How Information Moves Between Nodes

1. **`__start__` → `input_validation`**: Sanitizes the instruction, checks empty/length bounds (`<= 4000` chars) without calling an LLM, initializes counters, and writes the delimited `HumanMessage` to `AgentState.messages`. Invalid input routes immediately to `error_handling`.
2. **`intent_classification`**: Invokes `IntentClassificationChain`, extracts business intent, grounded entities, missing fields, and safety flags. Deterministic conditional edges route to `tool_discovery`, `clarification`, `business_assistance`, `unsupported_request`, or `error_handling`.
3. **`tool_discovery`**: Queries `ToolRegistry` and `ToolDiscovery` to populate `candidate_tools` (including schemas, `planned` status, permissions, and risk/approval policies).
4. **`reasoning` ↔ `tool_selection` ↔ `tool_validation` ↔ `execution` (Bounded Loop)**:
   - `reasoning` enforces iteration/LLM/tool budgets and selects `select_tool`, `request_clarification`, `generate_response`, or `stop`.
   - `tool_selection` binds candidate `StructuredTool`s via `ToolAdapter` and proposes tool calls.
   - `tool_validation` reuses `ToolCallValidator` + `AgentPolicyGuard` (blocking repeated identical tool calls, invalid types, unknown tools, missing parameters, and flagging sensitive actions for `approval`).
   - `approval` pauses execution safely at the human-approval boundary and routes to `response`.
   - `execution` runs validated low-risk calls exclusively through `ToolDispatcher` (`SIMULATION_HANDLERS`, `external_execution=false`), appends `ToolMessage`s + `simulated_tool_results`, and loops back to `reasoning` until complete or bounded limits trigger.
5. **`response` / `error_handling` → `__end__`**: Independently computes authoritative `AgentStatus`, aggregates structured simulation metrics, and returns a plain-English summary without claiming real external execution.
