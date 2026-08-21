from __future__ import annotations

import inspect
import json
import subprocess
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from evidence_packets.rq1.canonical import (
    CanonicalEvidenceSet,
    CorrelationDerivation,
    SourceArtifact,
    decompose_artifact,
)
from evidence_packets.rq1.collector import (
    CollectionRequest,
    ScenarioBlindCollector,
    SourceCapture,
)
from evidence_packets.rq1.controller import ExperimentController, ScenarioImplementation
from evidence_packets.rq1.diagnosis import (
    NEUTRAL_TASK,
    DiagnosticClaim,
    DiagnosticInput,
    DiagnosticOutput,
    DryRunTestDouble,
    IsolatedDiagnosticRunner,
    assert_context_isolation,
)
from evidence_packets.rq1.equivalence import verify_equivalence
from evidence_packets.rq1.freeze import (
    REQUIRED_COMPONENTS,
    FreezeComponent,
    ResolutionStatus,
    validate_attestation_commit,
    validate_component_hashes,
    validate_equivalence_gate,
    validate_freeze_components,
    validate_study_scope_status,
)
from evidence_packets.rq1.grading import (
    AdjudicationRubric,
    GroundTruthGrader,
    QualificationAdjudicationQueue,
)
from evidence_packets.rq1.leakage import lint_fixture_names, scan_artifacts
from evidence_packets.rq1.presentations import build_conventional, build_packet
from evidence_packets.rq1.references import EvidenceReference, ReferenceResolver
from evidence_packets.rq1.scenarios import (
    FIXTURES,
    ExecutionMetadata,
    check_repetition_independence,
)

NOW = datetime(2026, 8, 21, 12, tzinfo=UTC)
RUN_ID = "7f8c29aabbccddeeff00112233445566"


def request(run_id: str = RUN_ID) -> CollectionRequest:
    return CollectionRequest(
        run_id,
        "scheduled__2026-08-21T12:00:00Z",
        "transform:1",
        "invoke-47d9",
        "nightly-transform",
        NOW.isoformat(),
        (NOW + timedelta(minutes=5)).isoformat(),
    )


class Source:
    name = "airflow"

    def capture(self, collection_request: CollectionRequest) -> SourceCapture:
        content = {
            "dag_run_id": collection_request.dag_run_id,
            "task_id": "transform",
            "state": "success",
            "message": "Task completed",
        }
        artifact = SourceArtifact(
            "a-airflow",
            "airflow",
            "application/json",
            NOW.isoformat(),
            "task-instance.json",
            content,
        )
        return SourceCapture((artifact,))


class DbtSource:
    name = "dbt"

    def capture(self, collection_request: CollectionRequest) -> SourceCapture:
        content = {
            "metadata": {"run_id": collection_request.dag_run_id},
            "results": [{"unique_id": "model.operations.unit_01", "status": "success"}],
        }
        artifact = SourceArtifact(
            "a-dbt",
            "dbt",
            "application/json",
            NOW.isoformat(),
            "run_results.json",
            content,
        )
        return SourceCapture((artifact,))


def canonical() -> CanonicalEvidenceSet:
    return ScenarioBlindCollector((Source(), DbtSource()), lambda: NOW).collect(
        request()
    )


def packet_facts(packet):
    return tuple(
        fact for artifact in packet.materials for fact in artifact["facts"]
    )


def without_packet_pointer(packet, pointer: str):
    return replace(
        packet,
        materials=tuple(
            {
                **artifact,
                "facts": tuple(
                    fact for fact in artifact["facts"] if fact["pointer"] != pointer
                ),
            }
            for artifact in packet.materials
        ),
    )


def test_bookkeeping_does_not_leak_automatically_and_conventional_is_native() -> None:
    evidence = canonical()
    conventional = build_conventional(evidence)
    rendered = json.dumps(conventional, default=lambda x: x.__dict__)
    assert "fact_id" not in rendered and "artifact_id" not in rendered
    assert "correlation" not in rendered and "private_inventory_hash" not in rendered
    assert conventional.materials[0]["content"]["dag_run_id"].startswith("scheduled__")
    assert len(conventional.materials) == len(evidence.source_artifacts)


def test_packet_adds_no_observation_and_relationships_trace_to_native_facts() -> None:
    evidence = canonical()
    conventional, packet = build_conventional(evidence), build_packet(evidence)
    result = verify_equivalence(evidence, conventional, packet)
    assert result.valid and result.canonical_count == result.packet_count == 7
    assert packet.relationships[0]["rule"] == "equal-source-native-id"
    relation = next(
        x for x in result.derivations if x.classification == "derived-relationship"
    )
    assert len(relation.fact_ids) == 2
    assert conventional.schema_version == "rq1-view-v0.3.0"
    assert packet.schema_version == "rq1-view-v0.4.0"
    assert conventional.capture_notices == packet.capture_notices


def test_equivalence_rejects_dropped_raw_and_invented_packet_fact() -> None:
    evidence = canonical()
    conventional, packet = build_conventional(evidence), build_packet(evidence)
    assert not verify_equivalence(
        evidence, replace(conventional, materials=()), packet
    ).valid
    first = packet.materials[0]
    invented = (
        {**first, "facts": first["facts"] + ({"pointer": "/claim", "value": "invented"},)},
        *packet.materials[1:],
    )
    assert not verify_equivalence(
        evidence, conventional, replace(packet, materials=invented)
    ).valid


def test_lossless_decomposition_preserves_nested_arrays_scalars_and_empty_values() -> (
    None
):
    artifact = SourceArtifact(
        "complex",
        "dbt",
        "application/json",
        NOW.isoformat(),
        "artifact.json",
        {
            "results": [{"status": "success"}, {"status": "success"}],
            "nested": {"null": None, "false": False, "zero": 0},
            "empty_object": {},
            "empty_array": [],
        },
    )
    facts = decompose_artifact(artifact)
    pointers = {fact.pointer: fact.semantic_value for fact in facts}
    assert pointers["/results/0/status"] == pointers["/results/1/status"] == "success"
    assert len([x for x in facts if x.semantic_value == "success"]) == 2
    assert pointers["/nested/null"] is None and pointers["/nested/false"] is False
    assert pointers["/nested/zero"] == 0
    assert pointers["/empty_object"] == {} and pointers["/empty_array"] == []


def test_adversarial_missing_task_id_and_unique_id_fail_equivalence() -> None:
    evidence = canonical()
    missing_task = replace(
        evidence,
        factual_inventory=tuple(
            fact for fact in evidence.factual_inventory if fact.pointer != "/task_id"
        ),
    )
    result = verify_equivalence(
        missing_task, build_conventional(missing_task), build_packet(missing_task)
    )
    assert not result.valid and result.unmapped_source_datums == 1
    packet = build_packet(evidence)
    missing_unique = without_packet_pointer(packet, "/results/0/unique_id")
    result = verify_equivalence(evidence, build_conventional(evidence), missing_unique)
    assert not result.valid and result.source_to_packet_coverage < 1


def test_adversarial_duplicate_mapping_and_collapsed_equal_leaf_fail() -> None:
    evidence = canonical()
    original = evidence.factual_inventory[0]
    duplicated = replace(
        evidence,
        factual_inventory=evidence.factual_inventory
        + (replace(original, fact_id=original.fact_id + "-duplicate"),),
    )
    result = verify_equivalence(
        duplicated, build_conventional(duplicated), build_packet(duplicated)
    )
    assert not result.valid and result.duplicate_mappings == 1
    artifact = SourceArtifact(
        "equal",
        "source",
        "application/json",
        NOW.isoformat(),
        "equal.json",
        {"first": "same", "second": "same"},
    )
    equal = CanonicalEvidenceSet.from_artifacts(
        RUN_ID, NOW.isoformat(), "test", (artifact,)
    )
    packet = build_packet(equal)
    assert not verify_equivalence(
        equal,
        build_conventional(equal),
        replace(
            packet,
            materials=(
                {**packet.materials[0], "facts": (packet.materials[0]["facts"][0],)},
            ),
        ),
    ).valid


def test_adversarial_nested_loss_null_false_zero_and_relationship_reference_fail() -> (
    None
):
    artifact = SourceArtifact(
        "nested",
        "source",
        "application/json",
        NOW.isoformat(),
        "nested.json",
        {"rows": [{"value": None}, {"value": False}, {"value": 0}]},
    )
    evidence = CanonicalEvidenceSet.from_artifacts(
        RUN_ID, NOW.isoformat(), "test", (artifact,)
    )
    packet = build_packet(evidence)
    for pointer in ("/rows/0/value", "/rows/1/value", "/rows/2/value"):
        lossy = without_packet_pointer(packet, pointer)
        assert not verify_equivalence(
            evidence, build_conventional(evidence), lossy
        ).valid
    base = canonical()
    packet = build_packet(base)
    invalid = replace(
        base,
        correlation_derivations=(
            CorrelationDerivation(
                "rel-bad", ("not-a-fact",), "equal-source-native-id", "x"
            ),
        ),
    )
    result = verify_equivalence(invalid, build_conventional(invalid), packet)
    assert not result.valid and not result.relationships_traceable


def test_integrity_is_private_and_not_in_either_diagnostic_view() -> None:
    evidence = canonical()
    assert evidence.private_inventory_hash.startswith("sha256:")
    for view in (build_conventional(evidence), build_packet(evidence)):
        assert "integrity" not in json.dumps(view, default=lambda x: x.__dict__).lower()


def test_packet_groups_provenance_once_for_thousands_of_facts() -> None:
    artifact = SourceArtifact(
        "large", "dbt", "application/json", NOW.isoformat(), "manifest.json",
        {"rows": list(range(10_000))},
    )
    evidence = CanonicalEvidenceSet.from_artifacts(
        RUN_ID, NOW.isoformat(), "test", (artifact,)
    )
    packet = build_packet(evidence)
    assert len(packet.materials) == 1
    assert len(packet.materials[0]["facts"]) == 10_000
    assert len({fact["pointer"] for fact in packet.materials[0]["facts"]}) == 10_000
    rendered = json.dumps(packet, default=lambda value: value.__dict__)
    for metadata in ("artifact_ref", "source", "media_type", "captured_at", "native_name"):
        assert rendered.count(f'"{metadata}"') == 1
    assert verify_equivalence(evidence, build_conventional(evidence), packet).valid


def test_cross_condition_context_reuse_fails_and_distinct_contexts_pass() -> None:
    content = build_conventional(canonical())
    runner = IsolatedDiagnosticRunner(DryRunTestDouble())
    first = runner.run(DiagnosticInput(RUN_ID, NEUTRAL_TASK, content))
    with pytest.raises(RuntimeError):
        runner.run(DiagnosticInput(RUN_ID, NEUTRAL_TASK, content))
    second = IsolatedDiagnosticRunner(DryRunTestDouble()).run(
        DiagnosticInput(RUN_ID, NEUTRAL_TASK, build_packet(canonical()))
    )
    assert_context_isolation(first, second)
    assert first.input_bytes > 0 and first.elapsed_seconds >= 0


def test_diagnostic_runner_has_no_controller_or_ground_truth_dependency() -> None:
    import evidence_packets.rq1.diagnosis as module

    source = inspect.getsource(module)
    assert "controller" not in source and "ground_truth" not in source
    assert "packet" not in NEUTRAL_TASK.casefold()


def test_leakage_scanner_catches_private_tokens_but_allows_natural_error() -> None:
    natural = {"view": {"message": 'relation "unit_02" does not exist'}}
    assert scan_artifacts(natural, {"private-label", "impl-002"}).valid
    leaked = {"manifest": {"implementation": "impl-002"}}
    assert not scan_artifacts(leaked, {"private-label", "impl-002"}).valid


def test_fixture_names_are_neutral() -> None:
    assert not lint_fixture_names([Path(x.fixture_path) for x in FIXTURES])
    assert lint_fixture_names([Path("models/missing_relation.sql")])
    assert len(FIXTURES) == 13 and sum(x.primary for x in FIXTURES) == 12


def test_open_set_adjudication_metrics_alternatives_support_and_abstention() -> None:
    controller = ExperimentController()
    scenario = ScenarioImplementation(
        "impl-002", "relation-absence", ("database-outage",)
    )
    plan = controller.schedule((scenario,), 1, 9)[0]
    rubric = AdjudicationRubric(
        "rubric-v0.2.0",
        {
            "relation-absence": ("relation does not exist", "object is absent"),
            "database-outage": ("database unavailable", "connection refused"),
        },
    )
    registry, capability = controller.registry_for_grader
    grader = GroundTruthGrader(registry, capability, rubric)
    evidence = canonical()
    eq = replace(
        verify_equivalence(
            evidence, build_conventional(evidence), build_packet(evidence)
        ),
        run_id=plan.experiment_run_id,
    )

    class Backend:
        version = "test"

        def invoke(self, task, content):
            return DiagnosticOutput(
                "The relation does not exist",
                0.8,
                False,
                (
                    EvidenceReference(
                        "Airflow state success",
                        "airflow",
                        "task-instance.json",
                        "/state",
                        "success",
                    ),
                ),
                ("connection refused",),
                (
                    DiagnosticClaim(
                        "relation absent",
                        (
                            EvidenceReference(
                                "Airflow state success",
                                "airflow",
                                "task-instance.json",
                                "/state",
                                "success",
                            ),
                        ),
                    ),
                ),
            ), {"input_tokens": 20, "output_tokens": 8}

    record = IsolatedDiagnosticRunner(Backend()).run(
        DiagnosticInput(RUN_ID, NEUTRAL_TASK, {})
    )
    resolver = ReferenceResolver(evidence)
    grade = grader.grade(plan.experiment_run_id, record, eq, resolver, True)
    assert grade.correct and grade.alternative_discrimination == 1
    assert grade.evidence_support == 1 and grade.unsupported_assertions == 0
    abstain = IsolatedDiagnosticRunner(DryRunTestDouble()).run(
        DiagnosticInput(RUN_ID, NEUTRAL_TASK, {})
    )
    assert grader.grade(
        plan.experiment_run_id, abstain, eq, resolver, False
    ).justified_abstention


def test_invalid_trials_are_not_graded() -> None:
    controller = ExperimentController()
    plan = controller.schedule((ScenarioImplementation("impl-1", "x"),), 1, 1)[0]
    registry, capability = controller.registry_for_grader
    grader = GroundTruthGrader(
        registry, capability, AdjudicationRubric("v", {"x": ("x",)})
    )
    record = IsolatedDiagnosticRunner(DryRunTestDouble()).run(
        DiagnosticInput(RUN_ID, NEUTRAL_TASK, {})
    )
    eq = verify_equivalence(
        canonical(), build_conventional(canonical()), build_packet(canonical())
    )
    with pytest.raises(ValueError):
        grader.grade(
            plan.experiment_run_id,
            record,
            replace(eq, valid=False),
            ReferenceResolver(canonical()),
            False,
        )


def test_freeze_refuses_missing_or_unfrozen_components() -> None:
    with pytest.raises(ValueError):
        validate_freeze_components(
            (
                FreezeComponent(
                    "diagnostic_provider_model_config",
                    "Looks production ready",
                    "sha256:" + "a" * 64,
                    ResolutionStatus.UNRESOLVED,
                    "config.json",
                ),
            )
        )
    valid = verify_equivalence(
        canonical(), build_conventional(canonical()), build_packet(canonical())
    )
    validate_equivalence_gate((valid,))
    with pytest.raises(ValueError):
        validate_equivalence_gate((replace(valid, source_to_packet_coverage=0.9),))


def test_freeze_accepts_only_complete_concrete_component_records() -> None:
    components = tuple(
        FreezeComponent(
            name,
            "openai:gpt-5.4-2026-03-05"
            if name == "diagnostic_provider_model_config"
            else "v1",
            "sha256:" + "b" * 64,
            ResolutionStatus.RESOLVED,
            f"freeze/{name}.json",
        )
        for name in REQUIRED_COMPONENTS
    )
    validate_freeze_components(components)
    provider = next(
        x for x in components
        if x.component_name == "diagnostic_provider_model_config"
    )
    with pytest.raises(ValueError):
        validate_freeze_components(
            tuple(
                replace(provider, version="provider:latest") if x is provider else x
                for x in components
            )
        )


def test_freeze_rejects_stale_hash_and_dirty_study_scope() -> None:
    component = FreezeComponent(
        "protocol", "v1", "sha256:" + "0" * 64,
        ResolutionStatus.RESOLVED, "protocol.md",
    )
    with pytest.raises(ValueError, match="stale hashes"):
        validate_component_hashes((component,), {"protocol.md": b"changed"})
    for status in (("?? research/rq1/freeze_candidate/new.json",),
                   (" M src/evidence_packets/rq1/presentations.py",)):
        with pytest.raises(ValueError, match="not clean"):
            validate_study_scope_status(status)
    validate_study_scope_status(())


def test_two_stage_attestation_is_committed_and_retrievable(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.invalid"],
        cwd=tmp_path, check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test"], cwd=tmp_path, check=True
    )
    (tmp_path / "content.txt").write_text("content\n")
    subprocess.run(["git", "add", "content.txt"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "content"], cwd=tmp_path, check=True)
    content_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=tmp_path, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    paths = (
        "FREEZE_CANDIDATE.json", "FREEZE_GATE_VALIDATION.json", "git-state.json"
    )
    for path in paths:
        (tmp_path / path).write_text("{}\n")
    subprocess.run(["git", "add", *paths], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "attestation"], cwd=tmp_path, check=True)
    attestation = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=tmp_path, check=True,
        capture_output=True, text=True,
    ).stdout.strip()
    validate_attestation_commit(tmp_path, attestation, content_commit, paths)


def test_presentation_neutral_references_resolve_symmetrically() -> None:
    evidence = canonical()
    resolver = ReferenceResolver(evidence)
    conventional = EvidenceReference(
        "The Airflow task state is success",
        source="airflow",
        native_name="task-instance.json",
        quoted_value="success",
    )
    packet = EvidenceReference(
        "state is success",
        source="airflow",
        native_name="task-instance.json",
        pointer="/state",
        quoted_value="success",
    )
    assert resolver.resolve(conventional).resolution == "RESOLVED"
    assert resolver.resolve(conventional).fact_ids == resolver.resolve(packet).fact_ids
    duplicate_value = EvidenceReference("status is success", quoted_value="success")
    assert resolver.resolve(duplicate_value).resolution == "AMBIGUOUS"


def test_ambiguous_diagnosis_routes_without_treatment_identity() -> None:
    queue = QualificationAdjudicationQueue()
    assert queue.adjudicate(
        "It may be either absent or unavailable", ("a", "b")
    ) is None
    assert queue.pending == [
        {
            "diagnosis_text": "It may be either absent or unavailable",
            "allowed_classes": ("a", "b"),
            "blinded_fields": ("run_id", "treatment", "presentation"),
        }
    ]


def test_repetitions_require_genuine_distinguishable_executions() -> None:
    rows = tuple(
        ExecutionMetadata(
            str(i) * 32,
            (NOW + timedelta(seconds=i)).isoformat(),
            f"run-{i}",
            f"dbt-{i}",
            f"pg-{i}",
            f"hash-{i}",
            False,
        )
        for i in range(1, 3)
    )
    assert not check_repetition_independence(rows)
    assert check_repetition_independence((rows[0], rows[0]))


def test_trial_manifest_excludes_truth_and_marks_seed(tmp_path: Path) -> None:
    controller = ExperimentController()
    plans = controller.schedule(
        (ScenarioImplementation("impl-001", "private-label"),), 2, 8128
    )
    path = tmp_path / "trials.json"
    controller.write_trial_manifest(path, plans, "v0.2")
    rendered = path.read_text()
    assert "private-label" not in rendered and '"randomization_seed": 8128' in rendered
