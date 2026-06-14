"""Tests for pipeline orchestrator."""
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


class TestPipeline:
    """Tests for pipeline orchestrator."""

    def test_run_pipeline_empty(self):
        """Should run pipeline with empty input."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = make_test_config(tmpdir)

            # Mock LLM client to avoid real API calls
            mock_llm = MagicMock()

            state = run_pipeline(config)

            # Pipeline should complete without errors
            assert state is not None
            assert len(state.errors) == 0

    def test_run_pipeline_dry_run(self):
        """Should not write files in dry run mode."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = make_test_config(tmpdir)
            config.dry_run = True

            state = run_pipeline(config)

            # No output files should be created in dry run mode
            assert not Path(tmpdir, "refreshed_cases.xlsx").exists()
            assert not Path(tmpdir, "coverage_report.md").exists()

    def test_run_pipeline_with_guideline_error(self):
        """Should handle guideline parsing errors."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config = make_test_config(tmpdir)
            config.guidelines.path = "/nonexistent/guideline.md"

            state = run_pipeline(config)

            assert len(state.errors) > 0
            assert "Guideline parsing failed" in state.errors[0]
