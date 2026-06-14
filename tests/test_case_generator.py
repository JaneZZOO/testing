"""Tests for case generator."""
from unittest.mock import Mock

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from generator.case_generator import CaseGenerator, generate_cases
from models import FSRequirement, TestCase, GuidelineRules


def make_requirement(
    id: str = "FS-001",
    title: str = "Test Requirement",
    description: str = "Test description",
) -> FSRequirement:
    """Create a test FSRequirement."""
    return FSRequirement(
        id=id,
        title=title,
        description=description,
        keywords=["test", "keyword"],
        source_file="test.xlsx",
        source_location="Sheet1",
    )


def make_guidelines() -> GuidelineRules:
    """Create test guideline rules."""
    return GuidelineRules(
        required_fields=["Case ID", "Title", "Steps", "Expected Result"],
        valid_priorities=["P0", "P1", "P2", "P3"],
        valid_case_types=["Functional", "UI", "Boundary", "Exception"],
        case_id_pattern=r"^GUI-[A-Z]+-\d{3}$",
        design_methods=["equivalence_partitioning", "boundary_value"],
        raw_text="",
    )


class TestCaseGenerator:
    """Tests for CaseGenerator class."""

    def test_init(self):
        """Should initialize with LLM client and guidelines."""
        mock_llm = Mock()
        guidelines = make_guidelines()
        generator = CaseGenerator(mock_llm, guidelines)

        assert generator.llm_client is mock_llm
        assert generator.guidelines is guidelines
        assert generator.cases_per_requirement == 3

    def test_init_custom_params(self):
        """Should initialize with custom parameters."""
        mock_llm = Mock()
        guidelines = make_guidelines()
        generator = CaseGenerator(
            mock_llm,
            guidelines,
            design_methods=["scenario", "boundary_value"],
            cases_per_requirement=5,
        )

        assert generator.design_methods == ["scenario", "boundary_value"]
        assert generator.cases_per_requirement == 5

    def test_generate_empty_requirements(self):
        """Should return empty list for no requirements."""
        mock_llm = Mock()
        generator = CaseGenerator(mock_llm, make_guidelines())

        result = generator.generate([])

        assert result == []
        assert not mock_llm.chat_json.called

    def test_generate_single_requirement(self):
        """Should generate test cases for a single requirement."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "generated_test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "title": "Login with valid credentials",
                    "preconditions": "User account exists",
                    "steps": ["1. Enter username", "2. Enter password", "3. Click login"],
                    "expected_result": "User is logged in",
                    "test_type": "Functional",
                    "priority": "P0",
                    "input_data": "username: test, password: Pass123",
                    "test_environment": "Chrome, Windows",
                },
                {
                    "id": "GUI-LOGIN-002",
                    "title": "Login with invalid password",
                    "preconditions": "User account exists",
                    "steps": ["1. Enter username", "2. Enter wrong password", "3. Click login"],
                    "expected_result": "Login fails with error message",
                    "test_type": "Boundary",
                    "priority": "P1",
                },
            ]
        }

        generator = CaseGenerator(mock_llm, make_guidelines())

        requirements = [make_requirement("FS-001", "User Login")]
        result = generator.generate(requirements)

        assert len(result) == 2
        assert result[0].id == "GUI-LOGIN-001"
        assert result[0].title == "Login with valid credentials"
        assert result[0].matched_fs_ids == ["FS-001"]
        assert result[0].is_generated is True
        assert result[0].source_file == "generated"

    def test_generate_multiple_requirements(self):
        """Should generate test cases for multiple requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = [
            {
                "generated_test_cases": [
                    {
                        "id": "GUI-LOGIN-001",
                        "title": "Login test",
                        "preconditions": "None",
                        "steps": ["1. Step 1"],
                        "expected_result": "Result",
                        "test_type": "Functional",
                        "priority": "P1",
                    }
                ]
            },
            {
                "generated_test_cases": [
                    {
                        "id": "GUI-LOGOUT-001",
                        "title": "Logout test",
                        "preconditions": "User is logged in",
                        "steps": ["1. Click logout"],
                        "expected_result": "User is logged out",
                        "test_type": "Functional",
                        "priority": "P1",
                    }
                ]
            },
        ]

        generator = CaseGenerator(mock_llm, make_guidelines())

        requirements = [
            make_requirement("FS-001", "User Login"),
            make_requirement("FS-002", "User Logout"),
        ]
        result = generator.generate(requirements)

        assert len(result) == 2
        assert result[0].matched_fs_ids == ["FS-001"]
        assert result[1].matched_fs_ids == ["FS-002"]
        assert mock_llm.chat_json.call_count == 2

    def test_generate_steps_as_list(self):
        """Should parse steps as list even if returned as string."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "generated_test_cases": [
                {
                    "id": "GUI-LOGIN-001",
                    "title": "Test",
                    "preconditions": "None",
                    "steps": "1. Step one\n2. Step two\n3. Step three",
                    "expected_result": "Result",
                    "test_type": "Functional",
                    "priority": "P1",
                }
            ]
        }

        generator = CaseGenerator(mock_llm, make_guidelines())

        result = generator.generate([make_requirement()])

        assert len(result) == 1
        assert isinstance(result[0].steps, list)
        assert len(result[0].steps) == 3

    def test_generate_llm_error_returns_empty(self):
        """Should return empty list if LLM fails."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = Exception("LLM error")

        generator = CaseGenerator(mock_llm, make_guidelines())

        result = generator.generate([make_requirement()])

        assert result == []

    def test_generate_uses_design_methods(self):
        """Should include design methods in prompt."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {"generated_test_cases": []}

        guidelines = make_guidelines()
        generator = CaseGenerator(
            mock_llm,
            guidelines,
            design_methods=["equivalence_partitioning", "boundary_value"],
        )

        generator.generate([make_requirement()])

        # Verify LLM was called
        assert mock_llm.chat_json.called
        # The prompt should contain design methods context
        call_args = mock_llm.chat_json.call_args
        prompt = call_args[0][1]
        assert "equivalence_partitioning" in prompt.lower() or "boundary_value" in prompt.lower()

    def test_generate_uses_guidelines_context(self):
        """Should include guidelines in prompt."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {"generated_test_cases": []}

        guidelines = make_guidelines()
        guidelines.raw_text = "Custom guidelines text"
        generator = CaseGenerator(mock_llm, guidelines)

        generator.generate([make_requirement()])

        # Verify guidelines context was built
        call_args = mock_llm.chat_json.call_args
        prompt = call_args[0][1]
        assert "Custom guidelines text" in prompt

    def test_build_guidelines_context_from_rules(self):
        """Should build guidelines context from parsed rules when raw_text is empty."""
        mock_llm = Mock()
        guidelines = make_guidelines()
        guidelines.raw_text = ""  # Empty raw_text

        generator = CaseGenerator(mock_llm, guidelines)

        context = generator._build_guidelines_context()

        assert "Required fields:" in context
        assert "Case ID" in context
        assert "Valid priorities:" in context

    def test_build_design_methods_context(self):
        """Should build design methods context."""
        mock_llm = Mock()
        generator = CaseGenerator(
            mock_llm,
            make_guidelines(),
            design_methods=["equivalence_partitioning", "scenario"],
        )

        context = generator._build_design_methods_context()

        assert "Test Design Methods to Apply:" in context
        assert "Equivalence Partitioning" in context
        assert "Scenario Method" in context


def test_generate_cases_convenience_function():
    """Test the convenience function."""
    mock_llm = Mock()
    mock_llm.chat_json.return_value = {
        "generated_test_cases": [
            {
                "id": "GUI-LOGIN-001",
                "title": "Test",
                "preconditions": "None",
                "steps": ["1. Step 1"],
                "expected_result": "Result",
                "test_type": "Functional",
                "priority": "P1",
            }
        ]
    }

    result = generate_cases(
        [make_requirement()],
        mock_llm,
        make_guidelines(),
        design_methods=["equivalence_partitioning"],
        cases_per_requirement=3,
    )

    assert len(result) == 1
    assert result[0].is_generated is True
