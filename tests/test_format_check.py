"""Tests for format checker."""
from unittest.mock import Mock

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from analyzer.format_check import FormatChecker, check_format
from models import TestCase, GuidelineRules, FormatCheckResult


def make_guidelines() -> GuidelineRules:
    """Create test guideline rules."""
    return GuidelineRules(
        required_fields=["Case ID", "Title", "Preconditions", "Steps", "Expected Result", "Case Type", "Priority"],
        valid_priorities=["P0", "P1", "P2", "P3"],
        valid_case_types=["Functional", "UI", "Boundary", "Exception"],
        case_id_pattern=r"^GUI-[A-Z]+-\d{3}$",
    )


def make_testcase(
    id: str = "GUI-LOGIN-001",
    title: str = "Test Case",
    preconditions: str = "User is logged in",
    steps: list[str] = None,
    expected_result: str = "Expected result",
    case_type: str = "Functional",
    priority: str = "P1",
) -> TestCase:
    """Create a test TestCase."""
    return TestCase(
        id=id,
        title=title,
        preconditions=preconditions,
        steps=steps or ["1. Step 1", "2. Step 2"],
        expected_result=expected_result,
        case_type=case_type,
        priority=priority,
        source_file="test.xlsx",
    )


class TestFormatChecker:
    """Tests for FormatChecker class."""

    def test_init(self):
        """Should initialize with LLM client and guidelines."""
        mock_llm = Mock()
        guidelines = make_guidelines()
        checker = FormatChecker(mock_llm, guidelines)

        assert checker.llm_client is mock_llm
        assert checker.guidelines is guidelines

    def test_check_empty_cases(self):
        """Should return empty result for no test cases."""
        mock_llm = Mock()
        checker = FormatChecker(mock_llm, make_guidelines())

        result = checker.check([])

        assert result.total_cases == 0
        assert result.issues_found == 0
        assert result.details == []

    def test_check_valid_case_no_issues(self):
        """Should find no issues for a valid test case."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": [],
                    "automation_readiness": 0.95,
                    "suggestions": [],
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase()
        result = checker.check([tc])

        assert result.total_cases == 1
        assert result.passed == 1
        assert result.issues_found == 0

    def test_check_missing_required_field(self):
        """Should detect missing required fields."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": [],
                    "automation_readiness": 0.9,
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase(title="")  # Missing title
        result = checker.check([tc])

        assert result.issues_found >= 1
        issue = next((i for i in result.details if i.field == "Title"), None)
        assert issue is not None
        assert issue.issue_type == "missing"
        assert issue.severity == "high"

    def test_check_invalid_case_id_format(self):
        """Should detect invalid Case ID format."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "TC-001",
                    "format_issues": [],
                    "automation_readiness": 0.9,
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase(id="TC-001")  # Invalid format
        result = checker.check([tc])

        issue = next((i for i in result.details if i.field == "Case ID"), None)
        assert issue is not None
        assert issue.issue_type == "invalid_format"
        assert issue.auto_fixable is True

    def test_check_invalid_priority(self):
        """Should detect invalid priority value."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": [],
                    "automation_readiness": 0.9,
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase(priority="P9")  # Invalid priority
        result = checker.check([tc])

        issue = next((i for i in result.details if i.field == "Priority"), None)
        assert issue is not None
        assert issue.issue_type == "invalid_value"
        assert issue.auto_fixable is True

    def test_check_invalid_case_type(self):
        """Should detect invalid case type value."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": [],
                    "automation_readiness": 0.9,
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase(case_type="Invalid")  # Invalid case type
        result = checker.check([tc])

        issue = next((i for i in result.details if i.field == "Case Type"), None)
        assert issue is not None
        assert issue.issue_type == "invalid_value"

    def test_check_steps_not_numbered(self):
        """Should detect unnumbered steps."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": [],
                    "automation_readiness": 0.9,
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase(steps=["Click login", "Enter password"])  # Not numbered
        result = checker.check([tc])

        issue = next((i for i in result.details if i.field == "Steps"), None)
        assert issue is not None
        assert issue.issue_type == "format"
        assert issue.auto_fixable is True

    def test_check_llm_quality_low_score(self):
        """Should detect low automation readiness from LLM."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": [],
                    "automation_readiness": 0.3,  # Low score
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase()
        result = checker.check([tc])

        issue = next((i for i in result.details if i.issue_type == "not_automation_ready"), None)
        assert issue is not None
        assert issue.severity == "high"

    def test_check_llm_quality_issues(self):
        """Should report specific format issues from LLM."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": ["Step 2 is vague", "Missing specific data"],
                    "automation_readiness": 0.6,
                    "suggestions": ["Be more specific", "Add input data"],
                }
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase()
        result = checker.check([tc])

        llm_issues = [i for i in result.details if i.issue_type == "llm_quality"]
        assert len(llm_issues) == 2
        assert "vague" in llm_issues[0].description.lower()

    def test_check_llm_error_continues(self):
        """Should continue checking if LLM fails."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = Exception("LLM error")

        checker = FormatChecker(mock_llm, make_guidelines())

        tc = make_testcase(priority="P9")  # Has rule-based issue
        result = checker.check([tc])

        # Should still find rule-based issues even if LLM fails
        assert result.issues_found >= 1
        issue = next((i for i in result.details if i.field == "Priority"), None)
        assert issue is not None

    def test_check_multiple_cases(self):
        """Should check multiple test cases."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "format_issues": [],
                    "automation_readiness": 0.9,
                },
                {
                    "id": "GUI-LOGIN-002",
                    "format_issues": [],
                    "automation_readiness": 0.9,
                },
            ]
        }

        checker = FormatChecker(mock_llm, make_guidelines())

        test_cases = [make_testcase("GUI-LOGIN-001"), make_testcase("GUI-LOGIN-002")]
        result = checker.check(test_cases)

        assert result.total_cases == 2


def test_check_format_convenience_function():
    """Test the convenience function."""
    mock_llm = Mock()
    mock_llm.chat_json.return_value = {
        "test_cases": [
            {
                "id": "GUI-LOGIN-001",
                "format_issues": [],
                "automation_readiness": 0.9,
            }
        ]
    }

    result = check_format(
        [make_testcase()],
        mock_llm,
        make_guidelines(),
    )

    assert isinstance(result, FormatCheckResult)
    assert result.total_cases == 1
