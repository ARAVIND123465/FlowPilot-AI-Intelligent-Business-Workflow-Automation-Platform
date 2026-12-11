import re

from app.ai.workflow_planner.dag_builder import DAGBuilder, WorkflowDAGError
from app.schemas.workflow import (
    DetailedWorkflowStep,
    ParallelExecutionGroup,
    WorkflowCondition,
    WorkflowVisualizationEdge,
    WorkflowVisualizationNode,
    WorkflowVisualizationResult,
)

_UNSAFE_MERMAID_CHARS = re.compile(r"[\[\]\(\)\{\}<>\"`;\|\\]")


def sanitize_graph_label(text: str) -> str:
    """Escape/strip Mermaid and HTML control tokens from untrusted step names or conditions."""
    cleaned = _UNSAFE_MERMAID_CHARS.sub(" ", text or "")
    cleaned = cleaned.replace("-->", "->").replace("---", "-")
    cleaned = " ".join(cleaned.split()).strip()
    return cleaned[:90] if cleaned else "Step"


def _safe_node_id(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", raw)


class WorkflowVisualizer:
    """Generates Mermaid flowcharts and React Flow-ready node/edge graphs safely."""

    @staticmethod
    def visualize(
        *,
        steps: list[DetailedWorkflowStep],
        dependencies: dict[str, list[str]],
        parallel_groups: list[ParallelExecutionGroup] | None = None,
        conditions: list[WorkflowCondition] | None = None,
    ) -> WorkflowVisualizationResult:
        if not steps:
            return WorkflowVisualizationResult(
                mermaid="flowchart TD\n    EMPTY[No workflow steps]",
                nodes=[],
                edges=[],
                execution_groups=[],
                approval_nodes=[],
            )

        step_map = {s.step_id: s for s in steps}
        try:
            levels = DAGBuilder.from_dependencies([s.step_id for s in steps], dependencies).topological_levels()
        except WorkflowDAGError:
            levels = [[s.step_id] for s in steps]

        # Build condition lookup per target step
        cond_by_target: dict[str, str] = {}
        for c in conditions or []:
            label = sanitize_graph_label(
                f"if {c.field_reference} {c.operator.value} {c.operand if c.operand is not None else ''}"
            )
            for target in c.true_branch_steps:
                cond_by_target[target] = label

        nodes: list[WorkflowVisualizationNode] = []
        edges: list[WorkflowVisualizationEdge] = []
        approval_nodes: list[str] = []
        mermaid_lines: list[str] = ["flowchart TD"]

        # Map each step_id -> entry node id (either approval gate before the step, or the step itself)
        entry_node_for_step: dict[str, str] = {}

        for y_idx, wave in enumerate(levels):
            for x_idx, sid in enumerate(wave):
                step = step_map[sid]
                safe_sid = _safe_node_id(sid)
                safe_label = sanitize_graph_label(step.step_name or f"{step.tool.value}.{step.action.value}")

                if step.approval_requirement.required:
                    gate_id = f"{safe_sid}_approval"
                    approval_nodes.append(gate_id)
                    entry_node_for_step[sid] = gate_id

                    nodes.append(
                        WorkflowVisualizationNode(
                            id=gate_id,
                            type="approval_gate",
                            position={"x": x_idx * 260, "y": y_idx * 180},
                            data={
                                "label": f"Human Approval: {safe_label}",
                                "step_id": sid,
                                "risk_level": step.risk_level,
                                "requires_approval": True,
                            },
                        )
                    )
                    nodes.append(
                        WorkflowVisualizationNode(
                            id=safe_sid,
                            type="tool_step",
                            position={"x": x_idx * 260, "y": y_idx * 180 + 90},
                            data={
                                "label": safe_label,
                                "tool": step.tool.value,
                                "action": step.action.value,
                                "risk_level": step.risk_level,
                                "requires_approval": True,
                                "implementation_status": step.implementation_status,
                            },
                        )
                    )
                    mermaid_lines.append(f'    {gate_id}["Human Approval: {safe_label}"]')
                    mermaid_lines.append(f'    {safe_sid}["{safe_label} ({step.tool.value}.{step.action.value})"]')
                    mermaid_lines.append(f"    {gate_id} -->|approved| {safe_sid}")
                    edges.append(
                        WorkflowVisualizationEdge(
                            id=f"{gate_id}_to_{safe_sid}",
                            source=gate_id,
                            target=safe_sid,
                            label="approved",
                            conditional=True,
                        )
                    )
                else:
                    entry_node_for_step[sid] = safe_sid
                    nodes.append(
                        WorkflowVisualizationNode(
                            id=safe_sid,
                            type="tool_step",
                            position={"x": x_idx * 260, "y": y_idx * 180},
                            data={
                                "label": safe_label,
                                "tool": step.tool.value,
                                "action": step.action.value,
                                "risk_level": step.risk_level,
                                "requires_approval": False,
                                "implementation_status": step.implementation_status,
                            },
                        )
                    )
                    mermaid_lines.append(f'    {safe_sid}["{safe_label} ({step.tool.value}.{step.action.value})"]')

        # Add dependency edges connecting upstream steps -> downstream entry nodes
        for sid, prereqs in dependencies.items():
            target_node = entry_node_for_step.get(sid, _safe_node_id(sid))
            cond_label = cond_by_target.get(sid)
            for p_sid in prereqs:
                src_node = _safe_node_id(p_sid)
                edge_id = f"{src_node}_to_{target_node}"
                if cond_label:
                    mermaid_lines.append(f"    {src_node} -->|{cond_label}| {target_node}")
                else:
                    mermaid_lines.append(f"    {src_node} --> {target_node}")
                edges.append(
                    WorkflowVisualizationEdge(
                        id=edge_id,
                        source=src_node,
                        target=target_node,
                        label=cond_label,
                        conditional=bool(cond_label),
                    )
                )

        return WorkflowVisualizationResult(
            mermaid="\n".join(mermaid_lines),
            nodes=nodes,
            edges=edges,
            execution_groups=list(parallel_groups or []),
            approval_nodes=approval_nodes,
        )
