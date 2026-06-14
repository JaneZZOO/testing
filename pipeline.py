"""Pipeline orchestrator that runs all stages in sequence."""

import json
import logging
from pathlib import Path

from config import Config, load_config
from models import PipelineState, FSRequirement, TestCase, GuidelineRules
from llm.client import LLMClient
from parsers.guideline_parser import parse_guidelines
from parsers.fs_parser import FSParser
from parsers.case_parser import CaseParser
from matcher.semantic_match import SemanticMatcher
from analyzer.coverage import CoverageAnalyzer
from analyzer.format_check import FormatChecker
from generator.case_generator import CaseGenerator
from formatter.case_formatter import CaseFormatter
from output.report import ReportWriter
from output.excel_writer import ExcelWriter

logger = logging.getLogger(__name__)


def run_pipeline(config: Config) -> PipelineState:
    """Run the full test case refresh pipeline.

    Args:
        config: Validated configuration.

    Returns:
        PipelineState with all intermediate and final results.
    """
    state = PipelineState()

    # --- Setup ---
    logger.info("=" * 60)
    logger.info("Test Case Refresh Tool")
    logger.info("=" * 60)

    if config.dry_run:
        logger.info("DRY RUN MODE — no files will be written")

    # Initialize LLM client
    llm_client = LLMClient(config.llm)
    logger.info(f"LLM backend: {config.llm.backend} ({config.llm.model})")

    # --- Stage 1: Parse Guidelines ---
    logger.info("--- Stage 1: Parsing Guidelines ---")
    try:
        state.guidelines = parse_guidelines(config.guidelines.path)
        logger.info(
            f"  Loaded guidelines: {len(state.guidelines.required_fields)} required fields, "
            f"{len(state.guidelines.design_methods)} design methods"
        )
    except Exception as e:
        state.errors.append(f"Guideline parsing failed: {e}")
        logger.error(f"  Failed: {e}")
        return state

    # --- Stage 2: Parse FS ---
    logger.info("--- Stage 2: Parsing Functional Specs ---")
    for fs_path in config.fs.paths:
        try:
            parser = FSParser(llm_client)
            reqs = parser.parse(fs_path)
            state.requirements.extend(reqs)
        except Exception as e:
            msg = f"Failed to parse FS file '{fs_path}': {e}"
            state.warnings.append(msg)
            logger.warning(f"  {msg}")

    if not state.requirements:
        logger.warning("  No FS requirements extracted. Check input files.")
    else:
        # Re-index after merging multiple files
        for i, req in enumerate(state.requirements, start=1):
            req.id = f"FS-{i:03d}"

    # --- Stage 3: Parse Test Cases ---
    logger.info("--- Stage 3: Parsing Test Cases ---")
    for tc_path in config.test_cases.paths:
        try:
            parser = CaseParser(llm_client)
            cases = parser.parse(tc_path)
            state.test_cases.extend(cases)
        except Exception as e:
            msg = f"Failed to parse test case file '{tc_path}': {e}"
            state.warnings.append(msg)
            logger.warning(f"  {msg}")

    if not state.test_cases:
        logger.warning("  No test cases extracted. Check input files.")

    # Re-index test cases
    for i, tc in enumerate(state.test_cases, start=1):
        tc.id = f"TC-{i:03d}"

    # --- Stage 4: Semantic Matching ---
    logger.info("--- Stage 4: Semantic Matching ---")
    matcher = SemanticMatcher(
        llm_client,
        similarity_threshold=config.matching.similarity_threshold,
        chunk_size=config.matching.chunk_size,
    )
    matcher.match(
        requirements=state.requirements,
        test_cases=state.test_cases,
    )

    # --- Stage 5: Coverage Analysis ---
    logger.info("--- Stage 5: Coverage Analysis ---")
    analyzer = CoverageAnalyzer(llm_client)
    state.coverage_result = analyzer.analyze(
        requirements=state.requirements,
        test_cases=state.test_cases,
    )

    # --- Stage 6: Format Check ---
    logger.info("--- Stage 6: Format Check ---")
    checker = FormatChecker(
        llm_client=llm_client,
        guidelines=state.guidelines,
    )
    state.format_result = checker.check(test_cases=state.test_cases)

    # --- Stage 7: Generate Drafts for Gaps ---
    logger.info("--- Stage 7: Generating Draft Cases for Gaps ---")
    gap_requirements = [
        req
        for req in state.requirements
        if any(
            d.requirement_id == req.id and d.status == "gap"
            for d in state.coverage_result.details
        )
    ]

    generator = CaseGenerator(
        llm_client=llm_client,
        guidelines=state.guidelines,
        design_methods=config.generation.design_methods,
        max_cases_per_gap=config.generation.max_cases_per_gap,
    )
    state.generated_cases = generator.generate(gap_requirements)

    # --- Stage 8: Auto-fix ---
    logger.info("--- Stage 8: Auto-fixing Format Issues ---")
    formatter = CaseFormatter(
        llm_client=llm_client,
        guidelines=state.guidelines,
        auto_fix=True,
    )
    all_cases = state.test_cases + state.generated_cases
    _, state.auto_fixed_count = formatter.format_cases(all_cases, state.format_result.details)

    # --- Stage 9: Output ---
    if not config.dry_run:
        logger.info("--- Stage 9: Writing Output ---")

        all_cases = state.test_cases + state.generated_cases

        # Write Excel
        output_dir = Path(config.output.dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        cases_path = output_dir / config.output.cases_file
        excel_writer = ExcelWriter(str(cases_path))
        excel_writer.write(
            all_cases=all_cases,
            generated_cases=state.generated_cases,
            format_issues=state.format_result.details,
        )

        # Write report
        report_path = output_dir / config.output.report_file
        report_writer = ReportWriter(str(report_path))
        report_writer.write(
            coverage_result=state.coverage_result,
            format_result=state.format_result,
        )
    else:
        logger.info("--- Stage 9: DRY RUN — skipping output ---")

    # --- Summary ---
    logger.info("=" * 60)
    logger.info("Pipeline Complete")
    logger.info(f"  Requirements: {state.coverage_result.total_requirements}")
    logger.info(f"  Coverage: {state.coverage_result.coverage_rate:.1f}%")
    logger.info(
        f"  Test Cases: {len(state.test_cases)} original + {len(state.generated_cases)} generated"
    )
    logger.info(
        f"  Format Issues: {state.format_result.issues_found} ({state.auto_fixed_count} auto-fixed)"
    )
    if state.warnings:
        logger.info(f"  Warnings: {len(state.warnings)}")
        for w in state.warnings:
            logger.info(f"    - {w}")
    if state.errors:
        logger.info(f"  Errors: {len(state.errors)}")
        for e in state.errors:
            logger.info(f"    - {e}")
    logger.info("=" * 60)

    return state
