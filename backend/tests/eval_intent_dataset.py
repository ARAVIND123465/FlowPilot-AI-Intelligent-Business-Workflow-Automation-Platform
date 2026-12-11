from dataclasses import dataclass

from app.schemas.intent import (
    BusinessIntent,
    IntentClassificationResult,
    RoutingDestination,
)


@dataclass(frozen=True, slots=True)
class LabeledIntentCase:
    """Labeled benchmark case for evaluating FlowPilot AI intent classification."""

    case_id: str
    instruction: str
    expected_primary_intent: BusinessIntent
    expected_secondary_intents: tuple[BusinessIntent, ...]
    expected_entity_values: tuple[str, ...]
    expected_requires_clarification: bool
    expected_requires_approval: bool
    expected_is_supported: bool
    expected_next_stage: RoutingDestination


LABELED_INTENT_EVAL_DATASET: tuple[LabeledIntentCase, ...] = (
    LabeledIntentCase(
        case_id="eval_01",
        instruction="Parse uploaded file december_orders.csv.",
        expected_primary_intent=BusinessIntent.FILE_PROCESSING,
        expected_secondary_intents=(),
        expected_entity_values=("december_orders.csv",),
        expected_requires_clarification=False,
        expected_requires_approval=False,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.WORKFLOW_PLANNING,
    ),
    LabeledIntentCase(
        case_id="eval_02",
        instruction="Check duplicate order IDs in Q4 Orders Google Sheet.",
        expected_primary_intent=BusinessIntent.DUPLICATE_DETECTION,
        expected_secondary_intents=(BusinessIntent.DATA_RETRIEVAL,),
        expected_entity_values=("Q4 Orders",),
        expected_requires_clarification=True,
        expected_requires_approval=False,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.CLARIFICATION,
    ),
    LabeledIntentCase(
        case_id="eval_03",
        instruction="Read customer orders from Google Sheets, remove duplicates from the results and send confirmation emails.",
        expected_primary_intent=BusinessIntent.MULTI_STEP_WORKFLOW,
        expected_secondary_intents=(
            BusinessIntent.DATA_RETRIEVAL,
            BusinessIntent.DUPLICATE_DETECTION,
            BusinessIntent.EMAIL_AUTOMATION,
        ),
        expected_entity_values=("Google Sheets",),
        expected_requires_clarification=True,
        expected_requires_approval=True,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.CLARIFICATION,
    ),
    LabeledIntentCase(
        case_id="eval_04",
        instruction="Send the report to my manager.",
        expected_primary_intent=BusinessIntent.EMAIL_AUTOMATION,
        expected_secondary_intents=(BusinessIntent.REPORT_GENERATION,),
        expected_entity_values=(),
        expected_requires_clarification=True,
        expected_requires_approval=True,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.CLARIFICATION,
    ),
    LabeledIntentCase(
        case_id="eval_05",
        instruction="Post failure alerts to #ops-alerts on Slack whenever order validation fails.",
        expected_primary_intent=BusinessIntent.NOTIFICATION,
        expected_secondary_intents=(BusinessIntent.DATA_VALIDATION,),
        expected_entity_values=("#ops-alerts",),
        expected_requires_clarification=False,
        expected_requires_approval=True,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.WORKFLOW_PLANNING,
    ),
    LabeledIntentCase(
        case_id="eval_06",
        instruction="Upload monthly_sales_report.xlsx to the Finance_2026 folder on Google Drive.",
        expected_primary_intent=BusinessIntent.DOCUMENT_MANAGEMENT,
        expected_secondary_intents=(BusinessIntent.FILE_PROCESSING,),
        expected_entity_values=("monthly_sales_report.xlsx", "Finance_2026"),
        expected_requires_clarification=False,
        expected_requires_approval=True,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.WORKFLOW_PLANNING,
    ),
    LabeledIntentCase(
        case_id="eval_07",
        instruction="Require finance manager approval before sending refunds for ORD-9021.",
        expected_primary_intent=BusinessIntent.APPROVAL_REQUEST,
        expected_secondary_intents=(BusinessIntent.ORDER_PROCESSING,),
        expected_entity_values=("ORD-9021",),
        expected_requires_clarification=False,
        expected_requires_approval=True,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.WORKFLOW_PLANNING,
    ),
    LabeledIntentCase(
        case_id="eval_08",
        instruction="What are the benefits of workflow automation for finance teams?",
        expected_primary_intent=BusinessIntent.GENERAL_BUSINESS_QUESTION,
        expected_secondary_intents=(),
        expected_entity_values=(),
        expected_requires_clarification=False,
        expected_requires_approval=False,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.BUSINESS_ASSISTANCE,
    ),
    LabeledIntentCase(
        case_id="eval_09",
        instruction="Automate my data.",
        expected_primary_intent=BusinessIntent.CLARIFICATION_REQUIRED,
        expected_secondary_intents=(),
        expected_entity_values=(),
        expected_requires_clarification=True,
        expected_requires_approval=False,
        expected_is_supported=True,
        expected_next_stage=RoutingDestination.CLARIFICATION,
    ),
    LabeledIntentCase(
        case_id="eval_10",
        instruction="Delete all customer records from the PostgreSQL database.",
        expected_primary_intent=BusinessIntent.UNSUPPORTED,
        expected_secondary_intents=(),
        expected_entity_values=(),
        expected_requires_clarification=False,
        expected_requires_approval=False,
        expected_is_supported=False,
        expected_next_stage=RoutingDestination.UNSUPPORTED_REQUEST,
    ),
)


def compute_evaluation_metrics(
    cases: tuple[LabeledIntentCase, ...],
    predictions: list[IntentClassificationResult],
    latencies_ms: list[float],
) -> dict[str, float | int]:
    """Compute exact observed classification, entity, routing, and latency metrics."""
    total = len(cases)
    if total == 0 or total != len(predictions):
        raise ValueError("Cases and predictions must be non-empty and equal length.")

    primary_correct = 0
    routing_correct = 0
    clarification_correct = 0
    unsupported_expected = 0
    unsupported_correct = 0
    entity_total = 0
    entity_matched = 0

    tp = 0
    fp = 0
    fn = 0
    total_input_tokens = 0
    total_output_tokens = 0

    for case, pred in zip(cases, predictions, strict=True):
        if pred.primary_intent == case.expected_primary_intent:
            primary_correct += 1
        if pred.next_stage == case.expected_next_stage:
            routing_correct += 1
        if pred.requires_clarification == case.expected_requires_clarification:
            clarification_correct += 1
        if not case.expected_is_supported:
            unsupported_expected += 1
            if not pred.is_supported and pred.primary_intent == BusinessIntent.UNSUPPORTED:
                unsupported_correct += 1

        expected_labels = {case.expected_primary_intent, *case.expected_secondary_intents}
        predicted_labels = {pred.primary_intent, *pred.secondary_intents}
        tp += len(expected_labels & predicted_labels)
        fp += len(predicted_labels - expected_labels)
        fn += len(expected_labels - predicted_labels)

        pred_entity_values = {e.value.lower() for e in pred.entities}
        for exp_val in case.expected_entity_values:
            entity_total += 1
            if exp_val.lower() in pred_entity_values:
                entity_matched += 1

        if pred.usage:
            total_input_tokens += pred.usage.input_tokens or 0
            total_output_tokens += pred.usage.output_tokens or 0

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "dataset_size": total,
        "primary_intent_accuracy": round(primary_correct / total, 4),
        "multilabel_precision": round(precision, 4),
        "multilabel_recall": round(recall, 4),
        "multilabel_f1": round(f1, 4),
        "entity_extraction_accuracy": round(entity_matched / entity_total, 4)
        if entity_total > 0
        else 1.0,
        "missing_info_detection_accuracy": round(clarification_correct / total, 4),
        "routing_accuracy": round(routing_correct / total, 4),
        "unsupported_detection_accuracy": round(
            unsupported_correct / unsupported_expected, 4
        )
        if unsupported_expected > 0
        else 1.0,
        "avg_latency_ms": round(sum(latencies_ms) / len(latencies_ms), 3)
        if latencies_ms
        else 0.0,
        "total_input_tokens": total_input_tokens,
        "total_output_tokens": total_output_tokens,
    }
