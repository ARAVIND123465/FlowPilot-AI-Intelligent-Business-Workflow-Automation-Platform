from app.ai.tools.registry import ToolRegistry, get_tool_registry
from app.ai.workflow_planner.dag_builder import DAGBuilder
from app.schemas.workflow import DetailedWorkflowStep, ParallelExecutionGroup


class ParallelAnalyzer:
    """Identifies independent workflow steps and checks side-effect concurrency safety."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self._registry = registry or get_tool_registry()

    def analyze(
        self,
        steps: list[DetailedWorkflowStep],
        dependencies: dict[str, list[str]],
        *,
        max_group_size: int = 5,
    ) -> list[ParallelExecutionGroup]:
        """Compute topological waves and assess concurrency safety without executing tasks."""
        if not steps:
            return []

        step_map = {s.step_id: s for s in steps}
        dag = DAGBuilder.from_dependencies([s.step_id for s in steps], dependencies)
        levels = dag.topological_levels()

        groups: list[ParallelExecutionGroup] = []
        group_num = 1

        for wave in levels:
            if len(wave) <= 1:
                continue

            # Split waves exceeding max_group_size cleanly
            for start in range(0, len(wave), max_group_size):
                chunk = wave[start : start + max_group_size]
                if len(chunk) <= 1:
                    continue

                wave_steps = [step_map[sid] for sid in chunk]
                tools_writing_external: list[str] = []
                for ws in wave_steps:
                    action_def = self._registry.get_action(ws.tool.value, ws.action.value)
                    if action_def.modifies_external_data:
                        tools_writing_external.append(ws.tool.value)

                # Two writes to the same external system (e.g. two google_sheets updates) conflict
                duplicate_external_writers = len(tools_writing_external) != len(set(tools_writing_external))
                any_approval = any(ws.approval_requirement.required for ws in wave_steps)

                if duplicate_external_writers:
                    safe = False
                    rationale = (
                        "Steps share mutable writes to the same external integration and must be serialized."
                    )
                elif any_approval:
                    safe = True
                    rationale = (
                        "Independent steps target distinct capabilities/channels and are eligible for concurrent "
                        "execution only after their upstream validation and human approval gates succeed."
                    )
                else:
                    safe = True
                    rationale = (
                        "Read-only or non-conflicting analytical steps with satisfied upstream dependencies."
                    )

                groups.append(
                    ParallelExecutionGroup(
                        group_id=f"parallel_group_{group_num}",
                        step_ids=chunk,
                        safe_for_concurrent_execution=safe,
                        rationale=rationale,
                    )
                )
                group_num += 1

        return groups
