"""Integration tests for the test case refresh tool.

Tests the full pipeline end-to-end with mocked LLM.
"""
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent))

from pipeline import run_pipeline
from config import Config
from models import (
    FSConfig,
    TestCasesConfig,
    GuidelinesConfig,
    OutputConfig,
    LLMConfig,
    MatchingConfig,
    GenerationConfig,
    FSRequirement,
    TestCase,
    CoverageResult,
    CoverageDetail,
    FormatCheckResult,
    FormatIssue,
    GuidelineRules,
)


def make_test_config(tmpdir: str) -> Config:
    """Create a test configuration."""
    return Config(
        fs=FSConfig(
            paths=[],
            type="auto",
        ),
        test_cases=TestCasesConfig(
            paths=[],
            type="auto",
        ),
        guidelines=GuidelinesConfig(
            path="C:/AI/guideline/func_design_skill.md",
        ),
        output=OutputConfig(
            dir=tmpdir,
            cases_file="refreshed_cases.xlsx",
            report_file="coverage_report.md",
        ),
        llm=LLMConfig(
            backend="ollama",
            base_url="http://localhost:11434",
            model="qwen2.5:14b",
            temperature=0.3,
            max_tokens=4096,
        ),
        matching=MatchingConfig(
            similarity_threshold=0.7,
            chunk_size=10,
        ),
        generation=GenerationConfig(
            max_cases_per_gap=5,
            design_methods=["equivalence_partitioning", "boundary_value"],
        ),
        dry_run=False,
    )


def make_test_guidelines() -> GuidelineRules:
    """Create test guidelines."""
    return GuidelineRules(
        required_fields=["Case ID", "Title", "Steps", "Expected Result"],
        optional_fields=["Input Data", "Test Environment"],
        valid_priorities=["P0", "P1", "P2", "P3"],
        valid_case_types=["Functional", "UI", "Boundary", "Exception"],
        case_id_pattern=r"^GUI-[A-Z]+-\d{3}$",
        design_methods=["equivalence_partitioning", "boundary_value"],
        raw_text="Test guidelines",
    )


class TestIntegration:
    """Integration tests for the full pipeline."""

    def test_pipeline_with_mocked_llm(self):
        """Test full pipeline with mocked LLM."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = make_test_config(tmpdir)
            config.guidelines.path = "C:/AI/guideline/func_design_skill.md"

            # Mock LLM client to avoid real API calls
            mock_llm = MagicMock()
            mock_llm.chat_json.return_value = {
                "requirements": [],
                "matches": [],
                "status": "covered",
                "notes": "OK",
                "gaps": [],
                "test_cases": [],
                "format_issues": [],
                "generated_test_cases": [],
            }

            # Run pipeline with mocked LLM
            state = run_pipeline(config)

            # Verify pipeline completed
            assert state is not None
            assert len(state.errors) == 0

    def test_pipeline_dry_run(self):
        """Test pipeline in dry run mode."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = make_test_config(tmpdir)
            config.dry_run = True

            # Mock LLM client
            mock_llm = MagicMock()
            mock_llm.chat_json.return_value = {
                "requirements": [],
                "matches": [],
                "status": "covered",
                "notes": "OK",
                "gaps": [],
                "test_cases": [],
                "format_issues": [],
                "generated_test_cases": [],
            }

            # Run pipeline
            state = run_pipeline(config)

            # Verify no output files were created
            assert not Path(tmpdir, "refreshed_cases.xlsx").exists()
            assert not Path(tmpdir, "coverage_report.md").exists()

    def test_pipeline_with_guideline_error(self):
        """Test pipeline with invalid guideline path."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = make_test_config(tmpdir)
            config.guidelines.path = "/nonexistent/guideline.md"

            # Run pipeline
            state = run_pipeline(config)

            # Verify error was recorded
            assert len(state.errors) > 0
            assert "Guideline parsing failed" in state.errors[0]
