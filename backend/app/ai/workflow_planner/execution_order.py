from app.ai.workflow_planner.dag_builder import DAGBuilder


class ExecutionOrderGenerator:
    """Generates deterministic topological execution order for validated workflow DAGs."""

    @staticmethod
    def generate(step_ids: list[str], dependencies: dict[str, list[str]]) -> list[str]:
        """Return topological execution order without executing any workflow action."""
        dag = DAGBuilder.from_dependencies(step_ids, dependencies)
        return dag.topological_order()
