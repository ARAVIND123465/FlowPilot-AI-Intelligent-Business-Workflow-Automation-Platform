from app.ai.tools.registry import ToolRegistry, ToolRegistryError, get_tool_registry
from app.schemas.workflow import (
    DataMappingRule,
    DetailedWorkflowStep,
    WorkflowValidationIssue,
)

_FORBIDDEN_MAPPING_FIELDS: frozenset[str] = frozenset(
    {"api_key", "token", "password", "secret", "credential", "auth_header"}
)


def _is_type_compatible(source_type: str, target_type: str, source_field: str, target_param: str) -> bool:
    if source_type == target_type:
        return True
    # Allow structured dataset payloads ('rows' array) or file/report references to bind to *_reference inputs
    if target_param.endswith("_reference") and source_field in {
        "rows",
        "dataset_reference",
        "proposed_dataset_reference",
        "file_reference",
        "report_reference",
    }:
        return True
    if source_type in {"integer", "number"} and target_type in {"integer", "number"}:
        return True
    return False


class DataMapper:
    """Infers and deterministically validates inter-step data mappings."""

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self._registry = registry or get_tool_registry()

    def infer_mappings(
        self,
        steps: list[DetailedWorkflowStep],
        dependencies: dict[str, list[str]],
    ) -> list[DataMappingRule]:
        """Derive safe schema-compatible DataMappingRules along resolved DAG dependencies."""
        step_map = {s.step_id: s for s in steps}
        mappings: list[DataMappingRule] = []
        seen: set[tuple[str, str, str, str]] = set()

        for step in steps:
            try:
                _, consumer_action = self._registry.validate_tool_action(
                    step.tool.value,
                    step.action.value,
                )
            except ToolRegistryError:
                continue

            consumer_fields = {f.name: f for f in consumer_action.input_schema.fields}
            prereq_ids = dependencies.get(step.step_id, [])

            for prereq_id in prereq_ids:
                producer = step_map.get(prereq_id)
                if producer is None:
                    continue
                try:
                    _, prod_action = self._registry.validate_tool_action(
                        producer.tool.value,
                        producer.action.value,
                    )
                except ToolRegistryError:
                    continue

                prod_outputs = {f.name: f for f in prod_action.output_schema.fields}

                # Priority 1: dataset_reference / proposed_dataset_reference -> dataset_reference
                if "dataset_reference" in consumer_fields and "dataset_reference" not in step.parameters:
                    src_field = (
                        "proposed_dataset_reference"
                        if "proposed_dataset_reference" in prod_outputs
                        else "dataset_reference"
                        if "dataset_reference" in prod_outputs
                        else "rows"
                        if "rows" in prod_outputs
                        else "file_reference"
                        if "file_reference" in prod_outputs
                        else None
                    )
                    if src_field:
                        key = (prereq_id, src_field, step.step_id, "dataset_reference")
                        if key not in seen:
                            seen.add(key)
                            mappings.append(
                                DataMappingRule(
                                    source_step=prereq_id,
                                    source_field=src_field,
                                    target_step=step.step_id,
                                    target_parameter="dataset_reference",
                                    data_type=prod_outputs[src_field].param_type.value,
                                    required=True,
                                )
                            )

                # Priority 2: report_reference / file_reference -> file_reference (for Drive upload)
                if "file_reference" in consumer_fields and "file_reference" not in step.parameters:
                    src_field = (
                        "report_reference"
                        if "report_reference" in prod_outputs
                        else "file_reference"
                        if "file_reference" in prod_outputs
                        else "proposed_dataset_reference"
                        if "proposed_dataset_reference" in prod_outputs
                        else None
                    )
                    if src_field:
                        key = (prereq_id, src_field, step.step_id, "file_reference")
                        if key not in seen:
                            seen.add(key)
                            mappings.append(
                                DataMappingRule(
                                    source_step=prereq_id,
                                    source_field=src_field,
                                    target_step=step.step_id,
                                    target_parameter="file_reference",
                                    data_type=prod_outputs[src_field].param_type.value,
                                    required=True,
                                )
                            )

        return mappings

    def validate_mappings(
        self,
        mappings: list[DataMappingRule],
        steps: list[DetailedWorkflowStep],
        dependencies: dict[str, list[str]],
    ) -> list[WorkflowValidationIssue]:
        """Validate source/target steps, output/input schemas, types, dependencies, and secrets."""
        issues: list[WorkflowValidationIssue] = []
        step_map = {s.step_id: s for s in steps}

        # Precompute transitive prerequisites for dependency verification
        def ancestors(sid: str) -> set[str]:
            visited: set[str] = set()
            stack = list(dependencies.get(sid, []))
            while stack:
                cur = stack.pop()
                if cur not in visited:
                    visited.add(cur)
                    stack.extend(dependencies.get(cur, []))
            return visited

        for rule in mappings:
            if (
                rule.source_field.lower() in _FORBIDDEN_MAPPING_FIELDS
                or rule.target_parameter.lower() in _FORBIDDEN_MAPPING_FIELDS
            ):
                issues.append(
                    WorkflowValidationIssue(
                        code="FORBIDDEN_CREDENTIAL_MAPPING",
                        severity="error",
                        step_id=rule.target_step,
                        field=rule.target_parameter,
                        message="Credentials and secret fields cannot be mapped between steps.",
                    )
                )
                continue

            src = step_map.get(rule.source_step)
            tgt = step_map.get(rule.target_step)
            if src is None:
                issues.append(
                    WorkflowValidationIssue(
                        code="MISSING_MAPPING_SOURCE_STEP",
                        severity="error",
                        step_id=rule.target_step,
                        message=f"Data mapping references unknown source_step '{rule.source_step}'.",
                    )
                )
                continue
            if tgt is None:
                issues.append(
                    WorkflowValidationIssue(
                        code="MISSING_MAPPING_TARGET_STEP",
                        severity="error",
                        step_id=rule.target_step,
                        message=f"Data mapping references unknown target_step '{rule.target_step}'.",
                    )
                )
                continue

            if rule.source_step not in ancestors(rule.target_step):
                issues.append(
                    WorkflowValidationIssue(
                        code="MISSING_MAPPING_DEPENDENCY",
                        severity="error",
                        step_id=rule.target_step,
                        message=(
                            f"Target step '{rule.target_step}' consumes data from '{rule.source_step}' "
                            "without a dependency edge."
                        ),
                    )
                )

            try:
                _, src_act = self._registry.validate_tool_action(src.tool.value, src.action.value)
                _, tgt_act = self._registry.validate_tool_action(tgt.tool.value, tgt.action.value)
            except ToolRegistryError:
                continue

            src_outputs = {f.name: f for f in src_act.output_schema.fields}
            tgt_inputs = {f.name: f for f in tgt_act.input_schema.fields}

            if rule.source_field not in src_outputs:
                issues.append(
                    WorkflowValidationIssue(
                        code="MISSING_SOURCE_OUTPUT_FIELD",
                        severity="error",
                        step_id=rule.source_step,
                        field=rule.source_field,
                        message=(
                            f"Action '{src.tool.value}.{src.action.value}' does not output '{rule.source_field}'."
                        ),
                    )
                )
                continue

            if rule.target_parameter not in tgt_inputs:
                issues.append(
                    WorkflowValidationIssue(
                        code="MISSING_TARGET_INPUT_PARAMETER",
                        severity="error",
                        step_id=rule.target_step,
                        field=rule.target_parameter,
                        message=(
                            f"Action '{tgt.tool.value}.{tgt.action.value}' has no input parameter '{rule.target_parameter}'."
                        ),
                    )
                )
                continue

            src_type = src_outputs[rule.source_field].param_type.value
            tgt_type = tgt_inputs[rule.target_parameter].param_type.value
            if not _is_type_compatible(src_type, tgt_type, rule.source_field, rule.target_parameter):
                issues.append(
                    WorkflowValidationIssue(
                        code="INCOMPATIBLE_DATA_MAPPING_TYPE",
                        severity="error",
                        step_id=rule.target_step,
                        field=rule.target_parameter,
                        message=(
                            f"Incompatible mapping types: '{rule.source_field}' ({src_type}) "
                            f"cannot bind to '{rule.target_parameter}' ({tgt_type})."
                        ),
                    )
                )

        return issues
