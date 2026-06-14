"""Tests for semantic matcher."""
from unittest.mock import Mock

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from matcher.semantic_match import SemanticMatcher, match_requirements
from models import FSRequirement, TestCase


def make_requirement(id: str = "FS-001", title: str = "Test Req") -> FSRequirement:
    """Create a test FSRequirement."""
    return FSRequirement(
        id=id,
        title=title,
        description=f"Description for {title}",
        keywords=["test", "keyword"],
        source_file="test.xlsx",
        source_location="Sheet1",
    )


def make_testcase(id: str = "TC-001", title: str = "Test Case") -> TestCase:
    """Create a test TestCase."""
    return TestCase(
        id=id,
        title=title,
        preconditions="None",
        steps=["1. Step 1", "2. Step 2"],
        expected_result="Expected result",
        case_type="Functional",
        priority="P1",
        source_file="test.xlsx",
    )


class TestSemanticMatcher:
    """Tests for SemanticMatcher class."""

    def test_init_default_params(self):
        """Should initialize with default parameters."""
        mock_llm = Mock()
        matcher = SemanticMatcher(mock_llm)

        assert matcher.similarity_threshold == 0.7
        assert matcher.chunk_size == 10

    def test_init_custom_params(self):
        """Should initialize with custom parameters."""
        mock_llm = Mock()
        matcher = SemanticMatcher(mock_llm, similarity_threshold=0.5, chunk_size=5)

        assert matcher.similarity_threshold == 0.5
        assert matcher.chunk_size == 5

    def test_match_empty_requirements_returns_empty(self):
        """Should return empty list when no requirements."""
        mock_llm = Mock()
        matcher = SemanticMatcher(mock_llm)

        result = matcher.match([], [make_testcase()])

        assert result == []
        assert not mock_llm.chat_json.called

    def test_match_empty_testcases_returns_empty(self):
        """Should return empty list when no test cases."""
        mock_llm = Mock()
        matcher = SemanticMatcher(mock_llm)

        result = matcher.match([make_requirement()], [])

        assert result == []
        assert not mock_llm.chat_json.called

    def test_match_populates_matched_fs_ids(self):
        """Should populate matched_fs_ids on test cases."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "matches": [
                {
                    "test_case_id": "TC-001",
                    "requirement_id": "FS-001",
                    "confidence": 0.85,
                    "reasoning": "Test covers requirement",
                }
            ]
        }

        matcher = SemanticMatcher(mock_llm, similarity_threshold=0.7)

        requirements = [make_requirement("FS-001")]
        test_cases = [make_testcase("TC-001")]

        matcher.match(requirements, test_cases)

        assert "FS-001" in test_cases[0].matched_fs_ids

    def test_match_filters_by_threshold(self):
        """Should filter out matches below threshold."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "matches": [
                {
                    "test_case_id": "TC-001",
                    "requirement_id": "FS-001",
                    "confidence": 0.9,
                },
                {
                    "test_case_id": "TC-001",
                    "requirement_id": "FS-002",
                    "confidence": 0.5,  # Below threshold
                },
            ]
        }

        matcher = SemanticMatcher(mock_llm, similarity_threshold=0.7)

        requirements = [make_requirement("FS-001"), make_requirement("FS-002")]
        test_cases = [make_testcase("TC-001")]

        result = matcher.match(requirements, test_cases)

        assert len(result) == 1
        assert result[0]["requirement_id"] == "FS-001"
        assert "FS-001" in test_cases[0].matched_fs_ids
        assert "FS-002" not in test_cases[0].matched_fs_ids

    def test_match_multiple_requirements_per_case(self):
        """Should handle multiple requirements matching one test case."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "matches": [
                {"test_case_id": "TC-001", "requirement_id": "FS-001", "confidence": 0.8},
                {"test_case_id": "TC-001", "requirement_id": "FS-002", "confidence": 0.75},
            ]
        }

        matcher = SemanticMatcher(mock_llm, similarity_threshold=0.7)

        requirements = [make_requirement("FS-001"), make_requirement("FS-002")]
        test_cases = [make_testcase("TC-001")]

        matcher.match(requirements, test_cases)

        assert len(test_cases[0].matched_fs_ids) == 2

    def test_chunk_requirements(self):
        """Should split requirements into chunks of correct size."""
        mock_llm = Mock()
        matcher = SemanticMatcher(mock_llm, chunk_size=3)

        requirements = [make_requirement(f"FS-{i:03d}") for i in range(10)]
        chunks = matcher._chunk_requirements(requirements)

        assert len(chunks) == 4  # ceil(10/3)
        assert len(chunks[0]) == 3
        assert len(chunks[1]) == 3
        assert len(chunks[2]) == 3
        assert len(chunks[3]) == 1

    def test_match_llm_error_returns_empty(self):
        """Should return empty list if LLM call fails."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = Exception("LLM error")

        matcher = SemanticMatcher(mock_llm)

        result = matcher.match([make_requirement()], [make_testcase()])

        assert result == []

    def test_match_calls_llm_with_correct_system(self):
        """Should call LLM with the correct system prompt."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {"matches": []}

        matcher = SemanticMatcher(mock_llm)

        matcher.match([make_requirement()], [make_testcase()])

        # Verify LLM was called with system prompt
        call_args = mock_llm.chat_json.call_args
        assert call_args[0][0]  # System prompt is not empty

    def test_match_handles_empty_llm_response(self):
        """Should handle empty response from LLM."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {"matches": []}

        matcher = SemanticMatcher(mock_llm)

        result = matcher.match([make_requirement()], [make_testcase()])

        assert result == []


def test_match_requirements_convenience_function():
    """Test the convenience function."""
    mock_llm = Mock()
    mock_llm.chat_json.return_value = {
        "matches": [
            {"test_case_id": "TC-001", "requirement_id": "FS-001", "confidence": 0.9}
        ]
    }

    result = match_requirements(
        [make_requirement()],
        [make_testcase()],
        mock_llm,
        similarity_threshold=0.7,
        chunk_size=10,
    )

    assert len(result) == 1
