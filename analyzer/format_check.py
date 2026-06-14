"""Format Checker - Check test cases against guideline format rules.

Performs two types of checks:
1. Rule-based: Required fields, valid enum values, ID format
2. LLM-powered: Step specificity, automation readiness, clarity

Returns format issues with auto-fix suggestions where possible.
"""
import json
import logging
import re
from typing import Any

from llm.client import LLMClient
from llm.prompts import SYSTEM_TEST_DESIGNER, FORMAT_QUALITY_PROMPT
from models import (
    TestCase,
    GuidelineRules,
    FormatCheckResult,
    FormatIssue,
)

logger = logging.getLogger(__name__)


class FormatChecker:
    """Check test case format compliance against guidelines."""

    def __init__(self, llm_client: LLMClient, guidelines: GuidelineRules):
        """Initialize format checker.

        Args:
            llm_client: LLM client for quality checks
            guidelines: Parsed guideline rules
        """
        self.llm_client = llm_client
        self.guidelines = guidelines

    def check(self, test_cases: list[TestCase]) -> FormatCheckResult:
        """Check all test cases for format compliance.

        Args:
            test_cases: List of test cases to check

        Returns:
            FormatCheckResult with all issues found
        """
        if not test_cases:
            return FormatCheckResult(
                total_cases=0,
                passed=0,
                issues_found=0,
                auto_fixable=0,
                manual_fix_needed=0,
                details=[],
            )

        logger.info(f"Checking format for {len(test_cases)} test cases")

        all_issues = []

        for tc in test_cases:
            issues = self._check_single_case(tc)
            all_issues.extend(issues)

        auto_fixable = sum(1 for i in all_issues if i.auto_fixable)
        manual_needed = sum(1 for i in all_issues if not i.auto_fixable)
        passed = len(test_cases) - len({i.case_id for i in all_issues})

        logger.info(
            f"Format check: {passed} passed, {len(all_issues)} issues "
            f"({auto_fixable} auto-fixable, {manual_needed} manual)"
        )

        return FormatCheckResult(
            total_cases=len(test_cases),
            passed=max(passed, 0),
            issues_found=len(all_issues),
            auto_fixable=auto_fixable,
            manual_fix_needed=manual_needed,
            details=all_issues,
        )

    def _check_single_case(self, tc: TestCase) -> list[FormatIssue]:
        """Check a single test case for format issues.

        Args:
            tc: Test case to check

        Returns:
            List of FormatIssue objects
        """
        issues = []

        # Rule-based checks
        issues.extend(self._check_required_fields(tc))
        issues.extend(self._check_case_id_format(tc))
        issues.extend(self._check_valid_priority(tc))
        issues.extend(self._check_valid_case_type(tc))
        issues.extend(self._check_steps_numbered(tc))

        # LLM-powered quality checks
        issues.extend(self._check_quality_with_llm(tc))

        return issues

    def _check_required_fields(self, tc: TestCase) -> list[FormatIssue]:
        """Check that all required fields are present and non-empty.

        Args:
            tc: Test case to check

        Returns:
            List of FormatIssue objects
        """
        issues = []

        # Map field names to TestCase attributes
        field_map = {
            "Case ID": tc.id,
            "Title": tc.title,
            "Preconditions": tc.preconditions,
            "Steps": tc.steps,
            "Expected Result": tc.expected_result,
            "Case Type": tc.case_type,
            "Priority": tc.priority,
        }

        for field_name, value in field_map.items():
            is_required = field_name in self.guidelines.required_fields

            if is_required:
                # Check if empty or missing
                if isinstance(value, list):
                    is_empty = len(value) == 0
                elif isinstance(value, str):
                    is_empty = not value.strip()
                else:
                    is_empty = value is None

                if is_empty:
                    issues.append(
                        FormatIssue(
                            case_id=tc.id,
                            field=field_name,
                            issue_type="missing",
                            severity="high",
                            description=f"Required field '{field_name}' is empty or missing",
                            auto_fixable=False,
                            suggested_fix=f"Add a value for '{field_name}'",
                        )
                    )

        return issues

    def _check_case_id_format(self, tc: TestCase) -> list[FormatIssue]:
        """Check that Case ID matches the expected pattern.

        Args:
            tc: Test case to check

        Returns:
            List of FormatIssue objects
        """
        issues = []

        if tc.id:
            pattern = self.guidelines.case_id_pattern
            if not re.match(pattern, tc.id):
                issues.append(
                    FormatIssue(
                        case_id=tc.id,
                        field="Case ID",
                        issue_type="invalid_format",
                        severity="medium",
                        description=f"Case ID '{tc.id}' does not match pattern '{pattern}'",
                        auto_fixable=True,
                        suggested_fix="Reformat to match GUID-MODULE-NNN pattern",
                    )
                )

        return issues

    def _check_valid_priority(self, tc: TestCase) -> list[FormatIssue]:
        """Check that Priority is a valid value.

        Args:
            tc: Test case to check

        Returns:
            List of FormatIssue objects
        """
        issues = []

        if tc.priority and tc.priority not in self.guidelines.valid_priorities:
            issues.append(
                FormatIssue(
                    case_id=tc.id,
                    field="Priority",
                    issue_type="invalid_value",
                    severity="medium",
                    description=f"Priority '{tc.priority}' is not valid. "
                    f"Must be one of: {self.guidelines.valid_priorities}",
                    auto_fixable=True,
                    suggested_fix=f"Change to one of: {', '.join(self.guidelines.valid_priorities)}",
                )
            )

        return issues

    def _check_valid_case_type(self, tc: TestCase) -> list[FormatIssue]:
        """Check that Case Type is a valid value.

        Args:
            tc: Test case to check

        Returns:
            List of FormatIssue objects
        """
        issues = []

        if tc.case_type and tc.case_type not in self.guidelines.valid_case_types:
            issues.append(
                FormatIssue(
                    case_id=tc.id,
                    field="Case Type",
                    issue_type="invalid_value",
                    severity="medium",
                    description=f"Case Type '{tc.case_type}' is not valid. "
                    f"Must be one of: {self.guidelines.valid_case_types}",
                    auto_fixable=True,
                    suggested_fix=f"Change to one of: {', '.join(self.guidelines.valid_case_types)}",
                )
            )

        return issues

    def _check_steps_numbered(self, tc: TestCase) -> list[FormatIssue]:
        """Check that steps are numbered.

        Args:
            tc: Test case to check

        Returns:
            List of FormatIssue objects
        """
        issues = []

        if tc.steps:
            for i, step in enumerate(tc.steps):
                # Check if step starts with a number
                if not re.match(r"^\d+[\.\)]\s*", step.strip()):
                    issues.append(
                        FormatIssue(
                            case_id=tc.id,
                            field="Steps",
                            issue_type="format",
                            severity="low",
                            description=f"Step {i+1} is not numbered: '{step[:50]}...'",
                            auto_fixable=True,
                            suggested_fix=f"Add number prefix: '{i+1}. {step}'",
                        )
                    )
                    # Only report once per test case
                    break

        return issues

    def _check_quality_with_llm(self, tc: TestCase) -> list[FormatIssue]:
        """Use LLM to check quality and automation readiness.

        Args:
            tc: Test case to check

        Returns:
            List of FormatIssue objects
        """
        issues = []

        testcases_json = json.dumps(
            [
                {
                    "id": tc.id,
                    "title": tc.title,
                    "steps": tc.steps,
                    "expected_result": tc.expected_result,
                    "preconditions": tc.preconditions,
                    "input_data": tc.input_data,
                }
            ],
            indent=2,
        )

        try:
            prompt = FORMAT_QUALITY_PROMPT.format(testcases_json=testcases_json)
            response = self.llm_client.chat_json(SYSTEM_TEST_DESIGNER, prompt)

            # Process LLM response
            quality_results = response.get("test_cases", [])

            for result in quality_results:
                result_id = result.get("id", "")
                if result_id != tc.id:
                    continue

                # Check automation readiness score
                score = result.get("automation_readiness", 1.0)
                if score < 0.5:
                    issues.append(
                        FormatIssue(
                            case_id=tc.id,
                            field="Steps",
                            issue_type="not_automation_ready",
                            severity="high",
                            description=f"Test case has low automation readiness (score: {score:.2f})",
                            auto_fixable=False,
                            suggested_fix="Rewrite steps to be more specific and executable",
                        )
                    )

                # Process specific issues from LLM
                llm_issues = result.get("format_issues", [])
                suggestions = result.get("suggestions", [])

                for idx, issue_text in enumerate(llm_issues):
                    suggestion = suggestions[idx] if idx < len(suggestions) else ""
                    issues.append(
                        FormatIssue(
                            case_id=tc.id,
                            field="Quality",
                            issue_type="llm_quality",
                            severity="medium",
                            description=issue_text,
                            auto_fixable=False,
                            suggested_fix=suggestion,
                        )
                    )

        except Exception as e:
            logger.warning(f"LLM quality check failed for {tc.id}: {e}")
            # Don't add issues if LLM fails - just log the warning

        return issues


def check_format(
    test_cases: list[TestCase],
    llm_client: LLMClient,
    guidelines: GuidelineRules,
) -> FormatCheckResult:
    """Convenience function to check test case format.

    Args:
        test_cases: List of test cases
        llm_client: LLM client
        guidelines: Parsed guideline rules

    Returns:
        FormatCheckResult
    """
    checker = FormatChecker(llm_client, guidelines)
    return checker.check(test_cases)
