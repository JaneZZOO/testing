"""Tests for coverage analyzer."""
from unittest.mock import Mock

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from analyzer.coverage import CoverageAnalyzer, analyze_coverage
from models import FSRequirement, TestCase, CoverageResult


def make_requirement(id: str = "FS-001", title: str = "Test Req") -> FSRequirement:
    return FSRequirement(
        id=id,
        title=title,
        description=f"Description for {title}",
        keywords=["test"],
        source_file="test.xlsx",
        source_location="Sheet1",
    )


def make_testcase(
    id: str = "TC-001",
    title: str = "Test Case",
    case_type: str = "Functional",
    matched_fs_ids: list[str] = None,
) -> TestCase:
    return TestCase(
        id=id,
        title=title,
        preconditions="None",
        steps=["1. Step 1"],
        expected_result="Expected result",
        case_type=case_type,
        priority="P1",
        source_file="test.xlsx",
        matched_fs_ids=matched_fs_ids or [],
    )


class TestCoverageAnalyzer:
    """Tests for CoverageAnalyzer class."""

    def test_init(self):
        """Should initialize with LLM client."""
        mock_llm = Mock()
        analyzer = CoverageAnalyzer(mock_llm)
        assert analyzer.llm_client is mock_llm

    def test_analyze_empty_requirements(self):
        """Should return empty result for no requirements."""
        mock_llm = Mock()
        analyzer = CoverageAnalyzer(mock_llm)

        result = analyzer.analyze([], [make_testcase()])

        assert result.total_requirements == 0
        assert result.coverage_rate == 0.0
        assert result.details == []

    def test_analyze_gap_requirement(self):
        """Should identify requirements with no matching cases as gaps."""
        mock_llm = Mock()
        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [make_requirement("FS-001")]
        test_cases = [make_testcase("TC-001", matched_fs_ids=[])]

        result = analyzer.analyze(requirements, test_cases)

        assert result.total_requirements == 1
        assert result.uncovered_requirements == 1
        assert result.covered_requirements == 0

        assert len(result.details) == 1
        assert result.details[0].status == "gap"
        assert result.details[0].matched_case_ids == []

    def test_analyze_covered_requirement(self):
        """Should identify fully covered requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "status": "covered",
            "reasoning": "Both positive and negative cases covered",
            "gaps": [],
        }

        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [make_requirement("FS-001")]
        test_cases = [
            make_testcase("TC-001", matched_fs_ids=["FS-001"]),
            make_testcase("TC-002", matched_fs_ids=["FS-001"]),
        ]

        result = analyzer.analyze(requirements, test_cases)

        assert result.total_requirements == 1
        assert result.covered_requirements == 1
        assert result.uncovered_requirements == 0
        assert result.coverage_rate == 100.0

        assert result.details[0].status == "covered"
        assert len(result.details[0].matched_case_ids) == 2

    def test_analyze_partial_requirement(self):
        """Should identify partially covered requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "status": "partial",
            "reasoning": "Only happy path covered, no boundary tests",
            "gaps": ["Boundary testing", "Negative testing"],
        }

        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [make_requirement("FS-001")]
        test_cases = [make_testcase("TC-001", matched_fs_ids=["FS-001"])]

        result = analyzer.analyze(requirements, test_cases)

        assert result.total_requirements == 1
        assert result.partial_requirements == 1
        assert result.covered_requirements == 0
        assert result.coverage_rate == 0.0

        assert result.details[0].status == "partial"

    def test_analyze_mixed_coverage(self):
        """Should handle mix of covered, partial, and gap requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = [
            {"status": "covered", "reasoning": "Well tested", "gaps": []},
            {"status": "partial", "reasoning": "Missing edge cases", "gaps": []},
        ]

        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [
            make_requirement("FS-001"),
            make_requirement("FS-002"),
            make_requirement("FS-003"),  # No matching cases
        ]
        test_cases = [
            make_testcase("TC-001", matched_fs_ids=["FS-001"]),
            make_testcase("TC-002", matched_fs_ids=["FS-002"]),
        ]

        result = analyzer.analyze(requirements, test_cases)

        assert result.total_requirements == 3
        assert result.covered_requirements == 1
        assert result.partial_requirements == 1
        assert result.uncovered_requirements == 1
        assert result.coverage_rate == pytest.approx(33.33, abs=0.01)

    def test_analyze_llm_error_uses_heuristic(self):
        """Should use heuristic fallback when LLM fails."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = Exception("LLM error")

        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [make_requirement("FS-001")]
        # Two cases with different types -> heuristic says "covered"
        test_cases = [
            make_testcase("TC-001", case_type="Functional", matched_fs_ids=["FS-001"]),
            make_testcase("TC-002", case_type="Boundary", matched_fs_ids=["FS-001"]),
        ]

        result = analyzer.analyze(requirements, test_cases)

        assert result.details[0].status == "covered"
        assert "Heuristic" in result.details[0].notes

    def test_analyze_llm_error_partial_heuristic(self):
        """Should use partial heuristic for single case."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = Exception("LLM error")

        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [make_requirement("FS-001")]
        test_cases = [make_testcase("TC-001", matched_fs_ids=["FS-001"])]

        result = analyzer.analyze(requirements, test_cases)

        assert result.details[0].status == "partial"

    def test_build_requirement_case_map(self):
        """Should correctly map requirements to test cases."""
        mock_llm = Mock()
        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [make_requirement("FS-001"), make_requirement("FS-002")]
        test_cases = [
            make_testcase("TC-001", matched_fs_ids=["FS-001", "FS-002"]),
            make_testcase("TC-002", matched_fs_ids=["FS-001"]),
        ]

        req_map = analyzer._build_requirement_case_map(requirements, test_cases)

        assert len(req_map["FS-001"]) == 2
        assert len(req_map["FS-002"]) == 1

    def test_coverage_rate_calculation(self):
        """Should calculate coverage rate correctly."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "status": "covered",
            "reasoning": "OK",
            "gaps": [],
        }

        analyzer = CoverageAnalyzer(mock_llm)

        requirements = [
            make_requirement("FS-001"),
            make_requirement("FS-002"),
            make_requirement("FS-003"),
            make_requirement("FS-004"),
        ]
        test_cases = [
            make_testcase("TC-001", matched_fs_ids=["FS-001"]),
            make_testcase("TC-002", matched_fs_ids=["FS-002"]),
            # FS-003 and FS-004 are gaps
        ]

        result = analyzer.analyze(requirements, test_cases)

        assert result.coverage_rate == 50.0


def test_analyze_coverage_convenience_function():
    """Test the convenience function."""
    mock_llm = Mock()
    mock_llm.chat_json.return_value = {
        "status": "covered",
        "reasoning": "OK",
        "gaps": [],
    }

    result = analyze_coverage(
        [make_requirement()],
        [make_testcase(matched_fs_ids=["FS-001"])],
        mock_llm,
    )

    assert isinstance(result, CoverageResult)
    assert result.total_requirements == 1
