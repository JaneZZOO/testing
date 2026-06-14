"""Coverage Analyzer - Analyze test case coverage of FS requirements.

Determines coverage status for each requirement:
- "covered": Has matching test cases with positive AND negative/boundary coverage
- "partial": Has some matching cases but missing important test types
- "gap": No matching test cases at all
"""
import json
import logging
from typing import Any

from llm.client import LLMClient
from llm.prompts import SYSTEM_QA_ANALYST, COVERAGE_QUALITY_PROMPT
from models import (
    FSRequirement,
    TestCase,
    CoverageResult,
    CoverageDetail,
)

logger = logging.getLogger(__name__)


class CoverageAnalyzer:
    """Analyze coverage of FS requirements by test cases."""

    def __init__(self, llm_client: LLMClient):
        """Initialize coverage analyzer.

        Args:
            llm_client: LLM client for quality assessment
        """
        self.llm_client = llm_client

    def analyze(
        self,
        requirements: list[FSRequirement],
        test_cases: list[TestCase],
    ) -> CoverageResult:
        """Analyze coverage of requirements by test cases.

        Args:
            requirements: List of FS requirements
            test_cases: List of test cases (with matched_fs_ids populated)

        Returns:
            CoverageResult with details for each requirement
        """
        if not requirements:
            return CoverageResult(
                total_requirements=0,
                covered_requirements=0,
                partial_requirements=0,
                uncovered_requirements=0,
                coverage_rate=0.0,
                details=[],
            )

        logger.info(f"Analyzing coverage for {len(requirements)} requirements")

        # Build lookup: requirement_id -> list of matching test cases
        req_to_cases = self._build_requirement_case_map(requirements, test_cases)

        details = []
        covered = 0
        partial = 0
        uncovered = 0

        for req in requirements:
            matched_cases = req_to_cases.get(req.id, [])

            if not matched_cases:
                # No matching cases -> gap
                detail = CoverageDetail(
                    requirement_id=req.id,
                    requirement_title=req.title,
                    matched_case_ids=[],
                    status="gap",
                    notes="No matching test cases found",
                )
                uncovered += 1
            else:
                # Has matches -> assess quality with LLM
                status, notes = self._assess_coverage_quality(req, matched_cases)
                detail = CoverageDetail(
                    requirement_id=req.id,
                    requirement_title=req.title,
                    matched_case_ids=[tc.id for tc in matched_cases],
                    status=status,
                    notes=notes,
                )
                if status == "covered":
                    covered += 1
                else:
                    partial += 1

            details.append(detail)

        total = len(requirements)
        coverage_rate = (covered / total * 100) if total > 0 else 0.0

        logger.info(
            f"Coverage: {covered} covered, {partial} partial, {uncovered} gaps "
            f"({coverage_rate:.1f}%)"
        )

        return CoverageResult(
            total_requirements=total,
            covered_requirements=covered,
            partial_requirements=partial,
            uncovered_requirements=uncovered,
            coverage_rate=coverage_rate,
            details=details,
        )

    def _build_requirement_case_map(
        self,
        requirements: list[FSRequirement],
        test_cases: list[TestCase],
    ) -> dict[str, list[TestCase]]:
        """Build mapping from requirement ID to matching test cases.

        Args:
            requirements: List of requirements
            test_cases: List of test cases with matched_fs_ids

        Returns:
            Dict mapping requirement_id -> list of TestCase
        """
        req_map: dict[str, list[TestCase]] = {req.id: [] for req in requirements}

        for tc in test_cases:
            for req_id in tc.matched_fs_ids:
                if req_id in req_map:
                    req_map[req_id].append(tc)

        return req_map

    def _assess_coverage_quality(
        self,
        requirement: FSRequirement,
        matched_cases: list[TestCase],
    ) -> tuple[str, str]:
        """Assess coverage quality using LLM.

        Args:
            requirement: The FS requirement
            matched_cases: Test cases matched to this requirement

        Returns:
            Tuple of (status, notes) where status is "covered" or "partial"
        """
        requirement_json = json.dumps(
            {
                "id": requirement.id,
                "title": requirement.title,
                "description": requirement.description,
                "keywords": requirement.keywords,
            },
            indent=2,
        )

        testcases_json = json.dumps(
            [
                {
                    "id": tc.id,
                    "title": tc.title,
                    "steps": tc.steps,
                    "expected_result": tc.expected_result,
                    "test_type": tc.case_type,
                    "priority": tc.priority,
                }
                for tc in matched_cases
            ],
            indent=2,
        )

        try:
            prompt = COVERAGE_QUALITY_PROMPT.format(
                requirement_json=requirement_json,
                testcases_json=testcases_json,
            )

            response = self.llm_client.chat_json(SYSTEM_QA_ANALYST, prompt)

            status = response.get("status", "partial")
            reasoning = response.get("reasoning", "")
            gaps = response.get("gaps", [])

            notes = reasoning
            if gaps:
                notes += f" Gaps: {', '.join(gaps)}"

            return status, notes

        except Exception as e:
            logger.warning(f"Coverage quality assessment failed for {requirement.id}: {e}")
            # Fallback: if we have at least 2 cases with different types, call it covered
            types = {tc.case_type for tc in matched_cases}
            if len(matched_cases) >= 2 and len(types) >= 2:
                return "covered", "Heuristic: multiple test types present"
            return "partial", f"Assessment failed: {e}"


def analyze_coverage(
    requirements: list[FSRequirement],
    test_cases: list[TestCase],
    llm_client: LLMClient,
) -> CoverageResult:
    """Convenience function to analyze coverage.

    Args:
        requirements: List of FS requirements
        test_cases: List of test cases
        llm_client: LLM client

    Returns:
        CoverageResult
    """
    analyzer = CoverageAnalyzer(llm_client)
    return analyzer.analyze(requirements, test_cases)
