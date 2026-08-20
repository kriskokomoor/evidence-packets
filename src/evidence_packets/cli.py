from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from .assessment import (
    assess_corpus,
    load_corpus_snapshot,
    render_corpus_assessment_markdown,
    render_corpus_assessment_text,
    serialize_corpus_assessment,
    write_fixture_corpus,
)
from .assessment.repository import AssessmentRepositoryError
from .benchmark.corpus import load_scenario, load_scenarios
from .benchmark.evaluator import evaluate as evaluate_benchmark
from .benchmark.results import aggregate as aggregate_benchmark
from .benchmark.results import render_markdown as render_benchmark_markdown
from .benchmark.results import result_document, write_results
from .benchmark.synthetic import FIXED_TIME, mutate_packet, synthetic_packet
from .compatibility.v020 import (
    LegacyPacketLookupError,
    build_context,
    load_snapshot_from_database,
    load_snapshot_from_fixtures,
    translate_legacy_context,
)
from .serialization import serialize_packet_v030
from .service import collect
from .validation import validate_json_document


def _default_schema() -> Path:
    return Path(__file__).resolve().parent / "schemas" / "evidence-packet.schema.json"


def _default_assessment_schema() -> Path:
    return (
        Path(__file__).resolve().parent
        / "schemas"
        / "evidence-packet-corpus-assessment-v0.1.0.schema.json"
    )


def _default_v030_schema() -> Path:
    return (
        Path(__file__).resolve().parent
        / "schemas"
        / "evidence-packet-v0.3.0.schema.json"
    )


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(prog="evidence-packets")
    commands = root.add_subparsers(dest="subcommand", required=True)
    command = commands.add_parser("collect")
    command.add_argument("--project-dir", type=Path, default=Path.cwd())
    command.add_argument("--target-dir", type=Path)
    command.add_argument("--schema", type=Path, default=_default_schema())
    command.add_argument("--dsn", default=os.getenv("EVIDENCE_PACKETS_DSN"))
    command.add_argument("--output", type=Path)
    command.add_argument("--dbt-command")
    command.add_argument("--dbt-exit-code", type=int)
    command.add_argument("--source-key")

    assess = commands.add_parser("assess-corpus")
    assess.add_argument("--dsn", default=os.getenv("EVIDENCE_PACKETS_DSN"))
    assess.add_argument("--schema", default="operational_intelligence")
    assess.add_argument("--format", choices=("text", "json"), default="text")
    assess.add_argument("--output", type=Path)
    assess.add_argument("--include-samples", action="store_true")
    assess.add_argument("--sample-limit", type=int, default=5)

    render = commands.add_parser("render-corpus-report")
    render.add_argument("--input", type=Path, required=True)
    render.add_argument("--output", type=Path)

    export = commands.add_parser("export-corpus-fixtures")
    export.add_argument("--dsn", default=os.getenv("EVIDENCE_PACKETS_DSN"))
    export.add_argument("--schema", default="operational_intelligence")
    export.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tests/fixtures/corpus/v0.2.0"),
    )

    assemble = commands.add_parser("assemble-packet")
    assemble.add_argument("--dsn", default=os.getenv("EVIDENCE_PACKETS_DSN"))
    assemble.add_argument("--schema", default="operational_intelligence")
    assemble.add_argument(
        "--fixtures-root",
        type=Path,
        help=(
            "Read a sanitized fixture corpus (e.g. tests/fixtures/corpus/v0.2.0) "
            "instead of a live database. Mutually exclusive with --dsn."
        ),
    )
    assemble.add_argument("--collection-run-id")
    assemble.add_argument("--packet-id")
    assemble.add_argument("--schema-version", choices=("0.3.0",), default="0.3.0")
    assemble.add_argument("--format", choices=("json",), default="json")
    assemble.add_argument("--output", type=Path)
    assemble.add_argument(
        "--include-legacy-payload",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Embed captured artifact content_json in evidence items when available.",
    )
    assemble.add_argument(
        "--validate",
        action="store_true",
        help="Validate the assembled packet against the version 0.3.0 schema before output.",
    )

    benchmark = commands.add_parser("benchmark")
    benchmark_commands = benchmark.add_subparsers(
        dest="benchmark_command", required=True
    )
    benchmark_all = benchmark_commands.add_parser("all")
    benchmark_all.add_argument(
        "--output-dir", type=Path, default=Path("research/benchmark/results/latest")
    )
    benchmark_scenario = benchmark_commands.add_parser("scenario")
    benchmark_scenario.add_argument("scenario_id")
    benchmark_scenario.add_argument(
        "--output-dir", type=Path, default=Path("research/benchmark/results/latest")
    )
    benchmark_level = benchmark_commands.add_parser("level")
    benchmark_level.add_argument("level", choices=("A", "B", "C"))
    benchmark_level.add_argument(
        "--output-dir", type=Path, default=Path("research/benchmark/results/latest")
    )
    benchmark_report = benchmark_commands.add_parser("report")
    benchmark_report.add_argument(
        "--input",
        type=Path,
        default=Path("research/benchmark/results/latest/benchmark-results.json"),
    )
    benchmark_report.add_argument("--output", type=Path)
    return root


def _write_output(path: Path | None, text: str) -> None:
    if path is None:
        print(text, end="")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _required_dsn(dsn: str | None, *, action: str) -> str:
    if dsn:
        return dsn
    raise SystemExit(
        f"{action} requires a PostgreSQL DSN. Set EVIDENCE_PACKETS_DSN or pass --dsn."
    )


def _assemble_packet(args: argparse.Namespace) -> int:
    if bool(args.collection_run_id) == bool(args.packet_id):
        raise SystemExit(
            "assemble-packet requires exactly one of --collection-run-id or --packet-id."
        )
    if args.fixtures_root and args.dsn:
        raise SystemExit(
            "assemble-packet accepts only one of --fixtures-root or --dsn."
        )

    if args.fixtures_root:
        snapshot = load_snapshot_from_fixtures(args.fixtures_root)
    else:
        dsn = _required_dsn(args.dsn, action="Packet assembly")
        try:
            snapshot = load_snapshot_from_database(dsn, schema=args.schema)
        except AssessmentRepositoryError as exc:
            raise SystemExit(str(exc)) from exc

    try:
        context = build_context(
            snapshot,
            collection_run_id=args.collection_run_id,
            packet_id=args.packet_id,
            include_legacy_payload=args.include_legacy_payload,
        )
    except LegacyPacketLookupError as exc:
        raise SystemExit(str(exc)) from exc

    packet = translate_legacy_context(context)
    document = serialize_packet_v030(packet)
    if args.validate:
        validate_json_document(
            document, _default_v030_schema(), label="Evidence Packet v0.3.0"
        )
    payload = json.dumps(document, indent=2, sort_keys=True) + "\n"
    _write_output(args.output, payload)
    return 0


def _benchmark(args: argparse.Namespace) -> int:
    if args.benchmark_command == "report":
        document = json.loads(args.input.read_text(encoding="utf-8"))
        payload = render_benchmark_markdown(document.get("aggregate", document))
        _write_output(args.output, payload)
        return 0
    if args.benchmark_command == "level" and args.level == "C":
        raise SystemExit(
            "Level C is guarded: configure and run research/benchmark/level_c/harness.py "
            "against an isolated local reference environment. No Level C result was fabricated."
        )
    scenarios = (
        (load_scenario(args.scenario_id),)
        if args.benchmark_command == "scenario"
        else load_scenarios()
    )
    level = args.level if args.benchmark_command == "level" else "A"
    documents = []
    for index, scenario in enumerate(scenarios):
        packet = synthetic_packet(scenario)
        if level == "B":
            # A stable mutation matrix deliberately demonstrates evaluator sensitivity.
            packet = mutate_packet(
                packet,
                ("remove_required", "remove_provenance", "break_correlation")[
                    index % 3
                ],
            )
        evaluation = evaluate_benchmark(scenario, packet, evaluated_at=FIXED_TIME)
        documents.append(result_document(scenario, evaluation, level))
    results_path, report_path = write_results(documents, args.output_dir)
    report = aggregate_benchmark(documents)
    print(
        f"Benchmark {level}: {report['scenarios_executed']} scenarios; mean completeness "
        f"{report['average_required_evidence_completeness']}; results {results_path}; report {report_path}"
    )
    return 0


def main() -> int:
    args = parser().parse_args()
    if args.subcommand == "benchmark":
        return _benchmark(args)
    if args.subcommand == "assess-corpus":
        dsn = _required_dsn(args.dsn, action="Corpus assessment")
        try:
            snapshot = load_corpus_snapshot(
                dsn,
                schema=args.schema,
                include_samples=args.include_samples,
                sample_limit=args.sample_limit,
            )
        except AssessmentRepositoryError as exc:
            raise SystemExit(str(exc)) from exc
        assessment = assess_corpus(snapshot)
        if args.format == "json":
            document = serialize_corpus_assessment(assessment)
            validate_json_document(
                document,
                _default_assessment_schema(),
                label="Evidence Packet corpus assessment",
            )
            payload = json.dumps(document, indent=2, sort_keys=True) + "\n"
        else:
            payload = render_corpus_assessment_text(assessment)
        _write_output(args.output, payload)
        return 0

    if args.subcommand == "render-corpus-report":
        document = json.loads(args.input.read_text(encoding="utf-8"))
        markdown = render_corpus_assessment_markdown(document)
        _write_output(args.output, markdown)
        return 0

    if args.subcommand == "export-corpus-fixtures":
        dsn = _required_dsn(args.dsn, action="Fixture export")
        try:
            snapshot = load_corpus_snapshot(
                dsn, schema=args.schema, include_artifact_content=False
            )
        except AssessmentRepositoryError as exc:
            raise SystemExit(str(exc)) from exc
        written = write_fixture_corpus(snapshot, args.output_dir)
        print(f"Wrote {len(written)} fixture files to {args.output_dir}")
        return 0

    if args.subcommand == "assemble-packet":
        return _assemble_packet(args)

    project_dir = args.project_dir.resolve()
    target_dir = (args.target_dir or project_dir / "target").resolve()
    output = args.output or target_dir / "evidence_packet.json"

    packet, inserted = collect(
        project_dir=project_dir,
        target_dir=target_dir,
        schema_path=args.schema.resolve(),
        dsn=args.dsn,
        output_path=output,
        command=args.dbt_command,
        dbt_exit_code=args.dbt_exit_code,
        source_key=args.source_key,
    )
    state = "written"
    if inserted is True:
        state += " and inserted"
    elif inserted is False:
        state += "; invocation already existed"
    print(f"Evidence Packet {packet['identity']['packet_id']} {state}: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
