from __future__ import annotations

from typing import Any

from .models import CorpusAssessment
from .service import serialize_corpus_assessment


def render_corpus_assessment_text(assessment: CorpusAssessment) -> str:
    lines: list[str] = []
    lines.append("Evidence Packet Corpus Assessment")
    lines.append(f"Schema version: {assessment.assessment_schema_version}")
    lines.append(f"Generated at: {assessment.generated_at.isoformat()}")
    lines.append("")
    lines.append("Inventory")
    lines.append(f"- packets: {assessment.inventory.packet_count}")
    lines.append(f"- collection runs: {assessment.inventory.collection_run_count}")
    lines.append(f"- artifacts: {assessment.inventory.artifact_count}")
    lines.append(f"- node executions: {assessment.inventory.node_execution_count}")
    lines.append(f"- evidence sources: {assessment.inventory.evidence_source_count}")
    lines.append(
        f"- packet versions: {', '.join(assessment.inventory.assessed_packet_versions) or 'none'}"
    )
    if assessment.inventory.packet_started_at_range.earliest:
        lines.append(
            "- packet started_at range: "
            f"{assessment.inventory.packet_started_at_range.earliest.isoformat()} .. "
            f"{assessment.inventory.packet_started_at_range.latest.isoformat()}"
        )
    if assessment.inventory.collection_started_at_range.earliest:
        lines.append(
            "- collection started_at range: "
            f"{assessment.inventory.collection_started_at_range.earliest.isoformat()} .. "
            f"{assessment.inventory.collection_started_at_range.latest.isoformat()}"
        )
    lines.append("")
    lines.append("Packet Shape")
    lines.append(
        "- top-level sections: "
        + ", ".join(
            f"{section.section} ({section.packet_count})"
            for section in assessment.packet_shape.top_level_sections
        )
    )
    lines.append(
        "- node executions per packet: "
        f"min={assessment.packet_shape.node_execution_count.minimum}, "
        f"max={assessment.packet_shape.node_execution_count.maximum}, "
        f"median={assessment.packet_shape.node_execution_count.median:.1f}, "
        f"average={assessment.packet_shape.node_execution_count.average:.2f}"
    )
    lines.append(
        "- always-null fields: "
        + (", ".join(assessment.packet_shape.always_null_fields) or "none")
    )
    lines.append(
        "- intermittently absent fields: "
        + (", ".join(assessment.packet_shape.intermittently_absent_fields) or "none")
    )
    lines.append("")
    lines.append("Collection Outcomes")
    lines.extend(
        f"- {metric.value}: {metric.count}"
        for metric in assessment.collection_outcomes.status_counts
    )
    lines.append(
        f"- replay-linked runs: {assessment.collection_outcomes.replay_linked_run_count}"
    )
    lines.append(
        f"- true content conflicts: {assessment.collection_outcomes.true_content_conflict_count}"
    )
    lines.append(
        f"- still running: {assessment.collection_outcomes.incomplete_or_running_run_count}"
    )
    lines.append("")
    lines.append("Completeness")
    for metric in assessment.completeness.metrics:
        lines.append(
            f"- {metric.metric_id}: {metric.available_count}/{metric.total_count} ({metric.summary})"
        )
    lines.append("")
    lines.append("Deterministic Capabilities")
    for capability in assessment.capabilities:
        lines.append(
            f"- {capability.capability_id}: {capability.status} ({capability.summary})"
        )
    return "\n".join(lines) + "\n"


def render_corpus_assessment_markdown(
    document: dict[str, Any] | CorpusAssessment,
) -> str:
    data = (
        serialize_corpus_assessment(document)
        if isinstance(document, CorpusAssessment)
        else document
    )
    inventory = data["inventory"]
    shape = data["packet_shape"]
    outcomes = data["collection_outcomes"]
    completeness = {
        metric["metric_id"]: metric for metric in data["completeness"]["metrics"]
    }
    status_counts = {item["value"]: item["count"] for item in outcomes["status_counts"]}

    lines: list[str] = []
    lines.append("# Version 0.2.0 Corpus Assessment")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(
        "Version 0.2.0 demonstrates a reusable source-neutral collection substrate, "
        "while its packet projection remains dbt-specific."
    )
    lines.append("")
    lines.append("## Corpus Inventory")
    lines.append("")
    lines.append(f"- Packets: {inventory['packet_count']}")
    lines.append(f"- Collection runs: {inventory['collection_run_count']}")
    lines.append(f"- Artifacts: {inventory['artifact_count']}")
    lines.append(f"- Node executions: {inventory['node_execution_count']}")
    lines.append(f"- Evidence sources: {inventory['evidence_source_count']}")
    lines.append(
        "- Collection date range: "
        f"{inventory['collection_started_at_range']['earliest']} .. "
        f"{inventory['collection_started_at_range']['latest']}"
    )
    lines.append("")
    lines.append("## What The Packet Contains")
    lines.append("")
    lines.append(
        "All assessed packets contain the ten current top-level sections: "
        + ", ".join(section["section"] for section in shape["top_level_sections"])
        + "."
    )
    lines.append("")
    lines.append("## What Remains dbt-Specific")
    lines.append("")
    lines.append(
        "The current packet projection still assumes dbt concepts such as project "
        "name, invocation ID, dbt exit code, selection expression, dbt artifact "
        "names, dbt unique IDs, and adapter responses."
    )
    lines.append("")
    lines.append("## What Is Source-Neutral Already")
    lines.append("")
    lines.append(
        "The collection substrate is already source-neutral through evidence "
        "sources, collection runs, evidence artifacts, lifecycle statuses, "
        "capture outcomes, replay/conflict handling, integrity hashes, and "
        "redaction provenance."
    )
    lines.append("")
    lines.append("## Completeness And Reconstructability")
    lines.append("")
    lines.append(
        f"- Repository identity availability: {completeness['repository_identity_availability']['available_count']}/"
        f"{completeness['repository_identity_availability']['total_count']}"
    )
    lines.append(
        f"- Source reconstructability: {completeness['source_reconstructability']['available_count']}/"
        f"{completeness['source_reconstructability']['total_count']}"
    )
    lines.append(
        f"- catalog.json availability: {completeness['catalog_availability']['available_count']}/"
        f"{completeness['catalog_availability']['total_count']}"
    )
    lines.append(
        f"- sources.json availability: {completeness['sources_availability']['available_count']}/"
        f"{completeness['sources_availability']['total_count']}"
    )
    lines.append(
        f"- Required artifact completeness: {completeness['required_artifact_completeness']['available_count']}/"
        f"{completeness['required_artifact_completeness']['total_count']}"
    )
    lines.append(
        f"- Optional artifact completeness: {completeness['optional_artifact_completeness']['available_count']}/"
        f"{completeness['optional_artifact_completeness']['total_count']}"
    )
    lines.append("")
    lines.append("## Deterministic Capabilities")
    lines.append("")
    lines.extend(
        f"- `{capability['capability_id']}`: {capability['status']} - {capability['summary']}"
        for capability in data["capabilities"]
    )
    lines.append("")
    lines.append("## Implications For Version 0.3.0")
    lines.append("")
    lines.append(
        "Retain the generic collection substrate, refactor packet assembly so dbt "
        "becomes one evidence projection, and separate subject event, evidence "
        "items, deterministic findings, and packet-level completeness."
    )
    lines.append("")
    lines.append("## PostgreSQL Evidence Requirements")
    lines.append("")
    lines.extend(
        f"- `{requirement['requirement_id']}`: {requirement['summary']}"
        for requirement in data["future_source_requirements"]
    )
    lines.append("")
    lines.append("## Limitations")
    lines.append("")
    lines.append(
        f"- Small corpus size: {inventory['packet_count']} packets and {inventory['collection_run_count']} runs."
    )
    lines.append(
        f"- Successful-run bias: {status_counts.get('success', 0)} success runs dominate current examples."
    )
    lines.append(
        f"- Failed node examples: {completeness['failed_node_outcomes_present']['available_count']} observed."
    )
    lines.append(
        "- Incomplete historical artifact content and missing required artifacts "
        "remain part of the baseline."
    )
    lines.append("- Only one source type is represented.")
    lines.append("- No PostgreSQL-native runtime correlation is collected.")
    lines.append("- No packet is source-reconstructable.")
    lines.append("")
    return "\n".join(lines) + "\n"
