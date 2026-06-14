"""Tests for case formatter."""
from unittest.mock import Mock

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from formatter.case_formatter import CaseFormatter, format_cases
from models import TestCase, FormatIssue, GuidelineRules


def make_guidelines() -> GuidelineRules:
    """Create test guideline rules."""
    return GuidelineRules(
        required_fields=["Case ID", "Title", "Steps", "Expected Result"],
        valid_priorities=["P0", "P1", "P2", "P3"],
        valid_case_types=["Functional", "UI", "Boundary", "Exception"],
        case_id_pattern=r"^GUI-[A-Z]+-\d{3}$",
    )


def make_testcase(
    id: str = "GUI-LOGIN-001",
    title: str = "Test Case",
    steps: list[str] = None,
    priority: str = "P1",
    case_type: str = "Functional",
) -> TestCase:
    """Create a test TestCase."""
    return TestCase(
        id=id,
        title=title,
        preconditions="None",
        steps=steps or ["1. Step 1", "2. Step 2"],
        expected_result="Expected result",
        case_type=case_type,
        priority=priority,
        source_file="test.xlsx",
    )


def make_issue(
    case_id: str = "GUI-LOGIN-001",
    field: str = "Steps",
    issue_type: str = "format",
    auto_fixable: bool = True,
    description: str = "Issue",
    suggested_fix: str = "Fix it",
) -> FormatIssue:
    """Create a test FormatIssue."""
    return FormatIssue(
        case_id=case_id,
        field=field,
        issue_type=issue_type,
        severity="medium",
        description=description,
        auto_fixable=auto_fixable,
        suggested_fix=suggested_fix,
    )


class TestCaseFormatter:
    """Tests for CaseFormatter class."""

    def test_init(self):
        """Should initialize with LLM client and guidelines."""
        mock_llm = Mock()
        guidelines = make_guidelines()
        formatter = CaseFormatter(mock_llm, guidelines)

        assert formatter.llm_client is mock_llm
        assert formatter.guidelines is guidelines
        assert formatter.auto_fix is True

    def test_format_auto_fix_disabled(self):
        """Should return unchanged cases when auto_fix is False."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines(), auto_fix=False)

        tc = make_testcase()
        issues = [make_issue()]

        result, fixes = formatter.format_cases([tc], issues)

        assert result == [tc]
        assert fixes == 0

    def test_format_no_issues(self):
        """Should return unchanged cases when no issues."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase()
        result, fixes = formatter.format_cases([tc], [])

        assert result == [tc]
        assert fixes == 0

    def test_fix_step_numbering(self):
        """Should add numbers to unnumbered steps."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(steps=["Click login", "Enter password", "Submit form"])
        issues = [make_issue(field="Steps", issue_type="format", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert fixes >= 1
        assert result[0].steps[0].startswith("1.")
        assert result[0].steps[1].startswith("2.")
        assert result[0].steps[2].startswith("3.")

    def test_fix_step_numbering_preserves_existing(self):
        """Should not double-number already numbered steps."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(steps=["1. Step one", "2. Step two"])
        issues = [make_issue(field="Steps", issue_type="format", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert result[0].steps[0] == "1. Step one"
        assert result[0].steps[1] == "2. Step two"

    def test_fix_invalid_priority(self):
        """Should map invalid priority to closest valid value."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(priority="P5")
        issues = [make_issue(field="Priority", issue_type="invalid_value", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert fixes >= 1
        assert result[0].priority in ["P0", "P1", "P2", "P3"]

    def test_fix_invalid_priority_defaults_to_p2(self):
        """Should default to P2 for unparseable priority."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(priority="invalid")
        issues = [make_issue(field="Priority", issue_type="invalid_value", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert result[0].priority == "P2"

    def test_fix_invalid_case_type(self):
        """Should map invalid case type to closest valid value."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(case_type="boundary test")
        issues = [make_issue(field="Case Type", issue_type="invalid_value", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert fixes >= 1
        assert result[0].case_type == "Boundary"

    def test_fix_invalid_case_type_defaults_to_functional(self):
        """Should default to Functional for unrecognizable case type."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(case_type="performance")
        issues = [make_issue(field="Case Type", issue_type="invalid_value", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert result[0].case_type == "Functional"

    def test_fix_case_id_format(self):
        """Should reformat invalid case ID."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(id="TC-001")
        issues = [make_issue(case_id="TC-001", field="Case ID", issue_type="invalid_format", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert fixes >= 1
        assert result[0].id.startswith("GUI-")

    def test_fix_case_id_already_valid(self):
        """Should not change already valid case ID."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase(id="GUI-LOGIN-001")
        issues = [make_issue(field="Case ID", issue_type="invalid_format", auto_fixable=True)]

        result, fixes = formatter.format_cases([tc], issues)

        assert result[0].id == "GUI-LOGIN-001"

    def test_non_auto_fixable_issues_skipped(self):
        """Should skip issues that are not auto-fixable."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc = make_testcase()
        issues = [make_issue(auto_fixable=False)]

        result, fixes = formatter.format_cases([tc], issues)

        assert fixes == 0

    def test_format_multiple_cases(self):
        """Should format multiple test cases."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc1 = make_testcase(id="GUI-LOGIN-001", priority="P5")
        tc2 = make_testcase(id="GUI-LOGOUT-001", steps=["Click logout"])

        issues = [
            make_issue(case_id="GUI-LOGIN-001", field="Priority", issue_type="invalid_value"),
            make_issue(case_id="GUI-LOGOUT-001", field="Steps", issue_type="format"),
        ]

        result, fixes = formatter.format_cases([tc1, tc2], issues)

        assert len(result) == 2
        assert fixes >= 2

    def test_cases_without_issues_unchanged(self):
        """Should not modify cases that have no issues."""
        mock_llm = Mock()
        formatter = CaseFormatter(mock_llm, make_guidelines())

        tc1 = make_testcase(id="GUI-LOGIN-001")
        tc2 = make_testcase(id="GUI-LOGOUT-001", priority="P9")

        issues = [
            make_issue(case_id="GUI-LOGOUT-001", field="Priority", issue_type="invalid_value"),
        ]

        result, fixes = formatter.format_cases([tc1, tc2], issues)

        assert result[0].priority == "P1"  # Unchanged
        assert result[1].priority in ["P0", "P1", "P2", "P3"]  # Fixed


def test_format_cases_convenience_function():
    """Test the convenience function."""
    mock_llm = Mock()
    guidelines = make_guidelines()

    result, fixes = format_cases(
        [make_testcase()],
        [make_issue(field="Priority", issue_type="invalid_value")],
        mock_llm,
        guidelines,
    )

    assert isinstance(result, list)
    assert isinstance(fixes, int)
