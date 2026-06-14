"""Case Formatter - Auto-fix format issues in test cases.

Applies automatic fixes for:
- Missing step numbering
- Invalid priority/case type values
- Case ID format issues
- LLM-suggested improvements
"""
import logging
import re
from typing import Any

from llm.client import LLMClient
from llm.prompts import SYSTEM_TEST_DESIGNER, FORMAT_FIX_PROMPT
from models import TestCase, FormatIssue, GuidelineRules

logger = logging.getLogger(__name__)


class CaseFormatter:
    """Auto-fix format issues in test cases."""

    def __init__(
        self,
        llm_client: LLMClient,
        guidelines: GuidelineRules,
        auto_fix: bool = True,
    ):
        """Initialize case formatter.

        Args:
            llm_client: LLM client for complex fixes
            guidelines: Parsed guideline rules
            auto_fix: Whether to apply automatic fixes
        """
        self.llm_client = llm_client
        self.guidelines = guidelines
        self.auto_fix = auto_fix

    def format_cases(
        self,
        test_cases: list[TestCase],
        format_issues: list[FormatIssue],
    ) -> tuple[list[TestCase], int]:
        """Apply automatic fixes to test cases.

        Args:
            test_cases: List of test cases to fix
            format_issues: List of format issues to fix

        Returns:
            Tuple of (updated test cases, number of fixes applied)
        """
        if not self.auto_fix:
            logger.info("Auto-fix disabled, returning test cases unchanged")
            return test_cases, 0

        if not format_issues:
            logger.info("No format issues to fix")
            return test_cases, 0

        logger.info(f"Applying auto-fixes for {len(format_issues)} issues")

        # Build mapping: case_id -> list of issues
        issues_by_case = {}
        for issue in format_issues:
            if issue.case_id not in issues_by_case:
                issues_by_case[issue.case_id] = []
            issues_by_case[issue.case_id].append(issue)

        # Apply fixes
        fixes_applied = 0
        updated_cases = []

        for tc in test_cases:
            if tc.id in issues_by_case:
                issues = issues_by_case[tc.id]
                fixed_tc, fixes = self._fix_single_case(tc, issues)
                updated_cases.append(fixed_tc)
                fixes_applied += fixes
            else:
                updated_cases.append(tc)

        logger.info(f"Applied {fixes_applied} auto-fixes")

        return updated_cases, fixes_applied

    def _fix_single_case(
        self,
        tc: TestCase,
        issues: list[FormatIssue],
    ) -> tuple[TestCase, int]:
        """Apply fixes to a single test case.

        Args:
            tc: Test case to fix
            issues: List of issues for this test case

        Returns:
            Tuple of (fixed test case, number of fixes applied)
        """
        fixes = 0

        # Apply rule-based fixes first
        for issue in issues:
            if not issue.auto_fixable:
                continue

            if issue.field == "Steps" and issue.issue_type == "format":
                # Fix step numbering
                tc = self._fix_step_numbering(tc)
                fixes += 1
                logger.debug(f"Fixed step numbering for {tc.id}")

            elif issue.field == "Priority" and issue.issue_type == "invalid_value":
                # Fix invalid priority
                tc = self._fix_invalid_priority(tc)
                fixes += 1
                logger.debug(f"Fixed invalid priority for {tc.id}")

            elif issue.field == "Case Type" and issue.issue_type == "invalid_value":
                # Fix invalid case type
                tc = self._fix_invalid_case_type(tc)
                fixes += 1
                logger.debug(f"Fixed invalid case type for {tc.id}")

            elif issue.field == "Case ID" and issue.issue_type == "invalid_format":
                # Fix case ID format
                tc = self._fix_case_id_format(tc)
                fixes += 1
                logger.debug(f"Fixed case ID format for {tc.id}")

        # Apply LLM-suggested fixes for quality issues
        llm_issues = [i for i in issues if i.issue_type == "llm_quality"]
        if llm_issues:
            fixed_tc, llm_fixes = self._apply_llm_fixes(tc, llm_issues)
            if llm_fixes > 0:
                tc = fixed_tc
                fixes += llm_fixes
                logger.debug(f"Applied {llm_fixes} LLM fixes for {tc.id}")

        return tc, fixes

    def _fix_step_numbering(self, tc: TestCase) -> TestCase:
        """Fix step numbering by adding numbers.

        Args:
            tc: Test case to fix

        Returns:
            Test case with numbered steps
        """
        if not tc.steps:
            return tc

        numbered_steps = []
        for i, step in enumerate(tc.steps, start=1):
            # Check if step already has a number
            if re.match(r"^\d+[\.\)]\s*", step.strip()):
                numbered_steps.append(step)
            else:
                numbered_steps.append(f"{i}. {step}")

        tc.steps = numbered_steps
        return tc

    def _fix_invalid_priority(self, tc: TestCase) -> TestCase:
        """Fix invalid priority by mapping to closest valid value.

        Args:
            tc: Test case to fix

        Returns:
            Test case with valid priority
        """
        if not tc.priority:
            return tc

        # Map invalid priority to closest valid value
        valid_priorities = self.guidelines.valid_priorities

        # Try to extract priority number
        match = re.search(r"P(\d+)", tc.priority, re.IGNORECASE)
        if match:
            priority_num = int(match.group(1))
            # Find closest valid priority
            closest = min(valid_priorities, key=lambda p: abs(int(p[1:]) - priority_num))
            tc.priority = closest
        else:
            # Default to P2 (medium priority)
            tc.priority = "P2"

        return tc

    def _fix_invalid_case_type(self, tc: TestCase) -> TestCase:
        """Fix invalid case type by mapping to closest valid value.

        Args:
            tc: Test case to fix

        Returns:
            Test case with valid case type
        """
        if not tc.case_type:
            return tc

        valid_types = self.guidelines.valid_case_types
        current_type = tc.case_type.lower()

        # Try to find closest match
        for valid_type in valid_types:
            if current_type in valid_type.lower() or valid_type.lower() in current_type:
                tc.case_type = valid_type
                return tc

        # Default to Functional
        tc.case_type = "Functional"
        return tc

    def _fix_case_id_format(self, tc: TestCase) -> TestCase:
        """Fix case ID format to match GUID-MODULE-NNN pattern.

        Args:
            tc: Test case to fix

        Returns:
            Test case with formatted case ID
        """
        if not tc.id:
            return tc

        # Check if already matches pattern
        pattern = self.guidelines.case_id_pattern
        if re.match(pattern, tc.id):
            return tc

        # Try to extract components and reformat
        # Remove non-alphanumeric characters and split
        parts = re.split(r"[-_\s]+", tc.id)
        parts = [p.upper() for p in parts if p]

        if len(parts) >= 2:
            # Use first two parts as module identifier
            module = parts[0]
            # Find or create a number
            number = None
            for part in parts:
                if part.isdigit():
                    number = int(part)
                    break

            if number is None:
                number = 1

            tc.id = f"GUI-{module}-{number:03d}"
        else:
            # Can't parse, use default format
            tc.id = f"GUI-TEST-001"

        return tc

    def _apply_llm_fixes(
        self,
        tc: TestCase,
        llm_issues: list[FormatIssue],
    ) -> tuple[TestCase, int]:
        """Apply LLM-suggested fixes to test case.

        Args:
            tc: Test case to fix
            llm_issues: List of LLM quality issues

        Returns:
            Tuple of (fixed test case, number of fixes applied)
        """
        # Build prompt with issues and suggestions
        issues_json = "\n".join(
            f"- Issue: {issue.description}\n  Suggestion: {issue.suggested_fix}"
            for issue in llm_issues
        )

        testcase_json = (
            f"ID: {tc.id}\n"
            f"Title: {tc.title}\n"
            f"Steps:\n" + "\n".join(f"  {step}" for step in tc.steps) + "\n"
            f"Expected Result: {tc.expected_result}\n"
            f"Preconditions: {tc.preconditions}"
        )

        try:
            prompt = FORMAT_FIX_PROMPT.format(
                testcase_json=testcase_json,
                issues_json=issues_json,
            )

            response = self.llm_client.chat_json(SYSTEM_TEST_DESIGNER, prompt)

            # Apply LLM-suggested fixes
            fixes = 0

            # Update steps if provided
            if "steps" in response and isinstance(response["steps"], list):
                tc.steps = response["steps"]
                fixes += 1

            # Update expected result if provided
            if "expected_result" in response and response["expected_result"]:
                tc.expected_result = response["expected_result"]
                fixes += 1

            # Update preconditions if provided
            if "preconditions" in response and response["preconditions"]:
                tc.preconditions = response["preconditions"]
                fixes += 1

            return tc, fixes

        except Exception as e:
            logger.warning(f"LLM fix failed for {tc.id}: {e}")
            return tc, 0


def format_cases(
    test_cases: list[TestCase],
    format_issues: list[FormatIssue],
    llm_client: LLMClient,
    guidelines: GuidelineRules,
    auto_fix: bool = True,
) -> tuple[list[TestCase], int]:
    """Convenience function to format test cases.

    Args:
        test_cases: List of test cases to fix
        format_issues: List of format issues to fix
        llm_client: LLM client
        guidelines: Parsed guideline rules
        auto_fix: Whether to apply automatic fixes

    Returns:
        Tuple of (updated test cases, number of fixes applied)
    """
    formatter = CaseFormatter(llm_client, guidelines, auto_fix)
    return formatter.format_cases(test_cases, format_issues)
