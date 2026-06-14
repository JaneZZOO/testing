"""Case Generator - Generate test cases for uncovered requirements.

Uses LLM with test design methods:
- Equivalence Partitioning
- Boundary Value Analysis
- Scenario Method
- State Transition
- Orthogonal Array (combinatorial)
"""
import json
import logging
from typing import Any

from llm.client import LLMClient
from llm.prompts import SYSTEM_TEST_DESIGNER, TESTCASE_GENERATION_PROMPT
from models import FSRequirement, TestCase, GuidelineRules

logger = logging.getLogger(__name__)


class CaseGenerator:
    """Generate test cases for uncovered requirements using LLM."""

    def __init__(
        self,
        llm_client: LLMClient,
        guidelines: GuidelineRules,
        design_methods: list[str] = None,
        cases_per_requirement: int = 3,
    ):
        """Initialize case generator.

        Args:
            llm_client: LLM client for generation
            guidelines: Parsed guideline rules
            design_methods: List of design methods to use
            cases_per_requirement: Target number of test cases per requirement
        """
        self.llm_client = llm_client
        self.guidelines = guidelines
        self.design_methods = design_methods or ["equivalence_partitioning", "boundary_value"]
        self.cases_per_requirement = cases_per_requirement

    def generate(
        self,
        uncovered_requirements: list[FSRequirement],
    ) -> list[TestCase]:
        """Generate test cases for uncovered requirements.

        Args:
            uncovered_requirements: List of requirements without test coverage

        Returns:
            List of generated TestCase objects
        """
        if not uncovered_requirements:
            logger.info("No uncovered requirements to generate cases for")
            return []

        logger.info(
            f"Generating test cases for {len(uncovered_requirements)} requirements "
            f"using methods: {self.design_methods}"
        )

        all_generated_cases = []

        for req in uncovered_requirements:
            logger.info(f"Generating cases for {req.id}: {req.title}")
            cases = self._generate_for_requirement(req)
            all_generated_cases.extend(cases)

        logger.info(f"Generated {len(all_generated_cases)} test cases total")

        return all_generated_cases

    def _generate_for_requirement(
        self,
        requirement: FSRequirement,
    ) -> list[TestCase]:
        """Generate test cases for a single requirement.

        Args:
            requirement: The FS requirement to generate cases for

        Returns:
            List of generated TestCase objects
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

        # Build guidelines context
        guidelines_text = self._build_guidelines_context()

        # Build design methods context
        methods_text = self._build_design_methods_context()

        try:
            prompt = TESTCASE_GENERATION_PROMPT.format(
                requirement_json=requirement_json,
                guidelines_text=guidelines_text,
                design_methods=methods_text,
                cases_per_requirement=self.cases_per_requirement,
            )

            response = self.llm_client.chat_json(SYSTEM_TEST_DESIGNER, prompt)

            # Process generated cases
            generated_cases = []
            case_list = response.get("generated_test_cases", [])

            for case_data in case_list:
                try:
                    steps = case_data.get("steps", [])
                    if isinstance(steps, str):
                        steps = [s.strip() for s in steps.split("\n") if s.strip()]

                    tc = TestCase(
                        id=case_data.get("id", ""),
                        title=case_data.get("title", ""),
                        preconditions=case_data.get("preconditions", ""),
                        steps=steps,
                        expected_result=case_data.get("expected_result", ""),
                        case_type=case_data.get("test_type", "Functional"),
                        priority=case_data.get("priority", "P2"),
                        input_data=case_data.get("input_data", ""),
                        test_environment=case_data.get("test_environment", ""),
                        source_file="generated",
                        matched_fs_ids=[requirement.id],
                        is_generated=True,
                    )
                    generated_cases.append(tc)
                except Exception as e:
                    logger.warning(f"Failed to parse generated case: {e}")
                    continue

            logger.info(f"  Generated {len(generated_cases)} cases for {requirement.id}")

            return generated_cases

        except Exception as e:
            logger.error(f"Case generation failed for {requirement.id}: {e}")
            return []

    def _build_guidelines_context(self) -> str:
        """Build guidelines context string for LLM prompt.

        Returns:
            Formatted guidelines text
        """
        if self.guidelines.raw_text:
            return self.guidelines.raw_text

        # Build from parsed rules
        parts = []
        parts.append("Required fields:")
        parts.append(", ".join(self.guidelines.required_fields))
        parts.append("")
        parts.append("Valid priorities:")
        parts.append(", ".join(self.guidelines.valid_priorities))
        parts.append("")
        parts.append("Valid case types:")
        parts.append(", ".join(self.guidelines.valid_case_types))

        return "\n".join(parts)

    def _build_design_methods_context(self) -> str:
        """Build design methods context for LLM prompt.

        Returns:
            Formatted design methods text
        """
        method_descriptions = {
            "equivalence_partitioning": (
                "Equivalence Partitioning: Divide input data into valid and invalid classes. "
                "Test representative values from each class."
            ),
            "boundary_value": (
                "Boundary Value Analysis: Test at the boundaries of valid ranges. "
                "Test min-1, min, min+1, max-1, max, max+1."
            ),
            "scenario": (
                "Scenario Method: Test happy path (normal flow) and alternative paths "
                "(exceptions, errors, edge cases)."
            ),
            "state_transition": (
                "State Transition: Test all valid state transitions and invalid transitions. "
                "Verify state changes are correct."
            ),
            "orthogonal_array": (
                "Orthogonal Array: Use for combinatorial testing with multiple parameters. "
                "Select representative combinations."
            ),
        }

        parts = ["Test Design Methods to Apply:"]
        for method in self.design_methods:
            if method in method_descriptions:
                parts.append(f"- {method_descriptions[method]}")

        return "\n".join(parts)


def generate_cases(
    uncovered_requirements: list[FSRequirement],
    llm_client: LLMClient,
    guidelines: GuidelineRules,
    design_methods: list[str] = None,
    cases_per_requirement: int = 3,
) -> list[TestCase]:
    """Convenience function to generate test cases.

    Args:
        uncovered_requirements: List of requirements without coverage
        llm_client: LLM client
        guidelines: Parsed guideline rules
        design_methods: List of design methods to use
        cases_per_requirement: Target cases per requirement

    Returns:
        List of generated TestCase objects
    """
    generator = CaseGenerator(
        llm_client, guidelines, design_methods, cases_per_requirement
    )
    return generator.generate(uncovered_requirements)
