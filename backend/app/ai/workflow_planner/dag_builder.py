from collections import deque
from graphlib import CycleError, TopologicalSorter


class WorkflowDAGError(ValueError):
    """Raised when a workflow DAG violates structural or acyclicity rules."""


class DAGBuilder:
    """Directed Acyclic Graph builder backed by Python's graphlib.TopologicalSorter."""

    def __init__(self) -> None:
        self._nodes: list[str] = []
        self._node_set: set[str] = set()
        self._deps: dict[str, list[str]] = {}
        self._dependents: dict[str, list[str]] = {}

    def add_node(self, step_id: str) -> None:
        cleaned = step_id.strip()
        if not cleaned:
            raise WorkflowDAGError("Workflow step_id must not be empty.")
        if cleaned in self._node_set:
            raise WorkflowDAGError(f"Duplicate step identifier '{cleaned}' in workflow DAG.")
        self._nodes.append(cleaned)
        self._node_set.add(cleaned)
        self._deps[cleaned] = []
        self._dependents[cleaned] = []

    def add_dependency(self, step_id: str, depends_on_id: str) -> None:
        target = step_id.strip()
        prereq = depends_on_id.strip()
        if target not in self._node_set:
            raise WorkflowDAGError(f"Step '{target}' does not exist in workflow DAG.")
        if prereq not in self._node_set:
            raise WorkflowDAGError(
                f"Step '{target}' references nonexistent dependency '{prereq}'."
            )
        if target == prereq:
            raise WorkflowDAGError(f"Step '{target}' cannot depend on itself.")
        if prereq not in self._deps[target]:
            self._deps[target].append(prereq)
            self._dependents[prereq].append(target)

    @classmethod
    def from_dependencies(cls, step_ids: list[str], dependencies: dict[str, list[str]]) -> "DAGBuilder":
        dag = cls()
        for sid in step_ids:
            dag.add_node(sid)
        for sid, prereqs in dependencies.items():
            if sid not in dag._node_set:
                raise WorkflowDAGError(f"Dependency mapping references unknown step '{sid}'.")
            for p in prereqs:
                dag.add_dependency(sid, p)
        dag.validate()
        return dag

    def validate(self) -> list[str]:
        """Verify graph acyclicity and return deterministic topological order."""
        sorter: TopologicalSorter[str] = TopologicalSorter()
        for sid in self._nodes:
            sorter.add(sid, *self._deps[sid])
        try:
            order = list(sorter.static_order())
        except CycleError as exc:
            raise WorkflowDAGError(
                f"Workflow contains a circular dependency: {exc.args[-1] if exc.args else 'cycle detected'}."
            ) from exc
        return order

    def topological_order(self) -> list[str]:
        """Return deterministic topological order preserving insertion order for ties."""
        in_degree = {sid: len(self._deps[sid]) for sid in self._nodes}
        order_index = {sid: idx for idx, sid in enumerate(self._nodes)}
        ready = sorted((sid for sid, deg in in_degree.items() if deg == 0), key=lambda s: order_index[s])
        result: list[str] = []

        while ready:
            current = ready.pop(0)
            result.append(current)
            for child in self._dependents[current]:
                in_degree[child] -= 1
                if in_degree[child] == 0:
                    ready.append(child)
            ready.sort(key=lambda s: order_index[s])

        if len(result) != len(self._nodes):
            # Trigger standard TopologicalSorter diagnostic for clear cycle error
            self.validate()
        return result

    def topological_levels(self) -> list[list[str]]:
        """Group steps into DAG execution generations (waves) using TopologicalSorter.prepare()."""
        sorter: TopologicalSorter[str] = TopologicalSorter()
        for sid in self._nodes:
            sorter.add(sid, *self._deps[sid])
        try:
            sorter.prepare()
        except CycleError as exc:
            raise WorkflowDAGError(
                f"Workflow contains a circular dependency: {exc.args[-1] if exc.args else 'cycle detected'}."
            ) from exc

        order_index = {sid: idx for idx, sid in enumerate(self._nodes)}
        levels: list[list[str]] = []
        while sorter.is_active():
            ready = sorted(sorter.get_ready(), key=lambda s: order_index[s])
            levels.append(ready)
            sorter.done(*ready)
        return levels

    def root_nodes(self) -> list[str]:
        return [sid for sid in self._nodes if not self._deps[sid]]

    def terminal_nodes(self) -> list[str]:
        return [sid for sid in self._nodes if not self._dependents[sid]]

    def bfs_traversal(self) -> list[str]:
        """Breadth-first traversal starting from root nodes."""
        visited: set[str] = set()
        queue = deque(self.root_nodes())
        order: list[str] = []
        while queue:
            cur = queue.popleft()
            if cur in visited:
                continue
            visited.add(cur)
            order.append(cur)
            for nxt in self._dependents[cur]:
                if nxt not in visited:
                    queue.append(nxt)
        return order

    def dependencies_map(self) -> dict[str, list[str]]:
        return {sid: list(self._deps[sid]) for sid in self._nodes}
