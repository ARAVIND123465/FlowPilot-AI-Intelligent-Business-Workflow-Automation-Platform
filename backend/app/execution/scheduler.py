from app.core.config import Settings, get_settings
from app.schemas.workflow import DetailedWorkflowPlan, DetailedWorkflowStep


class ExecutionScheduler:
    """Computes safe concurrent batches of ready steps respecting resource & concurrency bounds."""

    def __init__(self, *, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def select_concurrent_batch(
        self,
        *,
        plan: DetailedWorkflowPlan,
        ready_steps: list[DetailedWorkflowStep],
    ) -> list[DetailedWorkflowStep]:
        """Select up to WORKFLOW_MAX_CONCURRENCY independent, resource-safe steps to run in parallel."""
        if len(ready_steps) <= 1:
            return ready_steps

        cap = max(1, self._settings.WORKFLOW_MAX_CONCURRENCY)

        # Build lookup of which pairs are explicitly marked safe by ParallelAnalyzer
        parallel_safe_sets: list[set[str]] = [
            set(group.step_ids)
            for group in plan.parallel_groups
            if group.safe_for_concurrent_execution
        ]

        # Track file targets to avoid concurrent write/read conflicts on same file path
        batch: list[DetailedWorkflowStep] = []
        used_write_targets: set[str] = set()

        for step in ready_steps:
            if len(batch) >= cap:
                break

            file_ref = str(
                step.parameters.get("output_path")
                or step.parameters.get("output_file")
                or step.parameters.get("file_path")
                or ""
            ).strip()
            is_write = step.action.value.startswith(("export_", "append_", "update_", "upload_"))

            if is_write and file_ref and file_ref in used_write_targets:
                continue

            # All read-only local data/csv/excel steps with no shared write target can run concurrently,
            # or steps inside the same ParallelAnalyzer safe group.
            batch_ids = {s.step_id for s in batch}
            if batch_ids:
                all_in_safe_group = any(
                    step.step_id in grp and batch_ids.issubset(grp) for grp in parallel_safe_sets
                )
                both_read_only_local = all(not s.action.value.startswith(("export_", "append_", "update_", "upload_", "send_")) for s in batch) and not is_write
                if not (all_in_safe_group or both_read_only_local):
                    continue

            if is_write and file_ref:
                used_write_targets.add(file_ref)
            batch.append(step)

        return batch or [ready_steps[0]]
