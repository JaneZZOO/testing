"""Tests for guideline parser."""
import tempfile
from pathlib import Path

import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from parsers.guideline_parser import GuidelineParser, parse_guidelines
from models import GuidelineRules


# Sample guideline content (based on actual guideline document)
SAMPLE_GUIDELINE = """---
name: gui-test-case-design
---

# GUI Test Case Design Methods

## Required Fields

| Field | Required | Description |
|-------|----------|-------------|
| Case ID | Yes | GUI-MODULE-001 |
| Test Item | Yes | Feature module or page |
| Case Title | Yes | One-sentence description |
| Preconditions | Yes | Data/environment/login state |
| Test Steps | Yes | Clear, executable, numbered |
| Input Data | No | Write out specific values |
| Expected Result | Yes | Observable and verifiable |
| Case Type | Yes | Functional/UI/Compatibility/Boundary/Exception |
| Priority | Yes | P0/P1/P2/P3 |

## Design Methods

- Equivalence Partitioning
- Boundary Value Analysis
- Scenario Method
- State Transition
- Orthogonal Array

## Quality Criteria

- Expected result must be observable and verifiable
- Steps should be numbered and specific
- Input data should be specific values, not generic
"""


class TestGuidelineParser:
    """Tests for GuidelineParser class."""

    def test_parse_required_fields(self):
        """Should extract required fields from table."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert "Case ID" in rules.required_fields
            assert "Test Item" in rules.required_fields
            assert "Case Title" in rules.required_fields
            assert "Preconditions" in rules.required_fields
            assert "Test Steps" in rules.required_fields
            assert "Expected Result" in rules.required_fields
            assert "Case Type" in rules.required_fields
            assert "Priority" in rules.required_fields
        finally:
            Path(temp_path).unlink()

    def test_parse_optional_fields(self):
        """Should extract optional fields from table."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert "Input Data" in rules.optional_fields
        finally:
            Path(temp_path).unlink()

    def test_parse_valid_priorities(self):
        """Should extract valid priority values."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert "P0" in rules.valid_priorities
            assert "P1" in rules.valid_priorities
            assert "P2" in rules.valid_priorities
            assert "P3" in rules.valid_priorities
        finally:
            Path(temp_path).unlink()

    def test_parse_valid_case_types(self):
        """Should extract valid case type values."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert "Functional" in rules.valid_case_types
            assert "Ui" in rules.valid_case_types
            assert "Compatibility" in rules.valid_case_types
            assert "Boundary" in rules.valid_case_types
            assert "Exception" in rules.valid_case_types
        finally:
            Path(temp_path).unlink()

    def test_parse_design_methods(self):
        """Should extract design methods."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert "Equivalence Partitioning" in rules.design_methods
            assert "Boundary Value Analysis" in rules.design_methods
            assert "Scenario Method" in rules.design_methods
            assert "State Transition" in rules.design_methods
            assert "Orthogonal Array" in rules.design_methods
        finally:
            Path(temp_path).unlink()

    def test_parse_quality_criteria(self):
        """Should extract quality criteria."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert len(rules.quality_criteria) > 0
            assert any("observable" in c.lower() for c in rules.quality_criteria)
            assert any("verifiable" in c.lower() for c in rules.quality_criteria)
        finally:
            Path(temp_path).unlink()

    def test_parse_case_id_pattern(self):
        """Should extract case ID pattern."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert rules.case_id_pattern == r"^[A-Z]+-[A-Z]+-\d{3}$"
        finally:
            Path(temp_path).unlink()

    def test_raw_text_preserved(self):
        """Should preserve raw text for LLM context."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
            f.write(SAMPLE_GUIDELINE)
            temp_path = f.name

        try:
            parser = GuidelineParser(temp_path)
            rules = parser.parse()

            assert rules.raw_text == SAMPLE_GUIDELINE
        finally:
            Path(temp_path).unlink()

    def test_file_not_found_raises(self):
        """Should raise FileNotFoundError if file doesn't exist."""
        parser = GuidelineParser("/nonexistent/path.md")

        with pytest.raises(FileNotFoundError):
            parser.parse()


def test_parse_guidelines_convenience_function():
    """Test the convenience function."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(SAMPLE_GUIDELINE)
        temp_path = f.name

    try:
        rules = parse_guidelines(temp_path)

        assert isinstance(rules, GuidelineRules)
        assert len(rules.required_fields) > 0
        assert len(rules.valid_priorities) > 0
    finally:
        Path(temp_path).unlink()
