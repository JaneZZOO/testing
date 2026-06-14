"""Deterministic guideline parser for test design guidelines.

Parses markdown guideline documents to extract:
- Required and optional fields
- Valid values for enums (priority, case type)
- Design methods
- Quality criteria
- Raw text for LLM context
"""
import re
from typing import Any

from models import GuidelineRules


class GuidelineParser:
    """Parser for test design guideline markdown files."""

    # Default valid values (from guideline document)
    DEFAULT_VALID_PRIORITIES = ["P0", "P1", "P2", "P3"]
    DEFAULT_VALID_CASE_TYPES = ["Functional", "UI", "Compatibility", "Boundary", "Exception"]
    DEFAULT_CASE_ID_PATTERN = r"^[A-Z]+-[A-Z]+-\d{3}$"

    # Keywords for design methods
    DESIGN_METHOD_KEYWORDS = [
        "equivalence partitioning",
        "boundary value analysis",
        "scenario method",
        "state transition",
        "orthogonal array",
    ]

    def __init__(self, guideline_path: str):
        """Initialize parser with guideline file path.

        Args:
            guideline_path: Path to the markdown guideline file
        """
        self.guideline_path = guideline_path

    def parse(self) -> GuidelineRules:
        """Parse the guideline file and extract rules.

        Returns:
            GuidelineRules dataclass with all extracted rules

        Raises:
            FileNotFoundError: If guideline file doesn't exist
        """
        with open(self.guideline_path, "r", encoding="utf-8") as f:
            content = f.read()

        rules = GuidelineRules()

        # Extract required fields from table
        rules.required_fields = self._extract_required_fields(content)

        # Extract optional fields
        rules.optional_fields = self._extract_optional_fields(content)

        # Extract valid values
        rules.valid_priorities = self._extract_valid_priorities(content)
        rules.valid_case_types = self._extract_valid_case_types(content)

        # Extract design methods
        rules.design_methods = self._extract_design_methods(content)

        # Extract quality criteria
        rules.quality_criteria = self._extract_quality_criteria(content)

        # Extract case ID pattern
        rules.case_id_pattern = self._extract_case_id_pattern(content)

        # Keep raw text for LLM context
        rules.raw_text = content

        return rules

    def _extract_required_fields(self, content: str) -> list[str]:
        """Extract required fields from the guideline table.

        Args:
            content: Markdown content

        Returns:
            List of required field names
        """
        required_fields = []

        # Look for table rows with "Yes" in the Required column
        # Pattern: | Field Name | Yes | Description |
        table_pattern = r"\|\s*([A-Za-z\s]+)\s*\|\s*Yes\s*\|"

        matches = re.findall(table_pattern, content, re.IGNORECASE)

        for field in matches:
            field = field.strip()
            if field and field not in required_fields:
                required_fields.append(field)

        return required_fields

    def _extract_optional_fields(self, content: str) -> list[str]:
        """Extract optional fields from the guideline table.

        Args:
            content: Markdown content

        Returns:
            List of optional field names
        """
        optional_fields = []

        # Look for table rows with "No" in the Required column
        table_pattern = r"\|\s*([A-Za-z\s]+)\s*\|\s*No\s*\|"

        matches = re.findall(table_pattern, content, re.IGNORECASE)

        for field in matches:
            field = field.strip()
            if field and field not in optional_fields:
                optional_fields.append(field)

        return optional_fields

    def _extract_valid_priorities(self, content: str) -> list[str]:
        """Extract valid priority values from guideline.

        Args:
            content: Markdown content

        Returns:
            List of valid priority values
        """
        # Look for priority values in format: P0/P1/P2/P3 or P0, P1, P2, P3
        priority_pattern = r"P[0-3]"
        matches = re.findall(priority_pattern, content)

        if matches:
            # Return unique values in order
            return list(dict.fromkeys(matches))

        return self.DEFAULT_VALID_PRIORITIES

    def _extract_valid_case_types(self, content: str) -> list[str]:
        """Extract valid case type values from guideline.

        Args:
            content: Markdown content

        Returns:
            List of valid case type values
        """
        # Look for case type values in format: Functional/UI/Compatibility/Boundary/Exception
        case_type_pattern = r"Functional|UI|Compatibility|Boundary|Exception"
        matches = re.findall(case_type_pattern, content, re.IGNORECASE)

        if matches:
            # Return unique values in order, with proper casing
            valid_types = []
            for match in dict.fromkeys(matches):
                # Capitalize first letter
                valid_types.append(match.capitalize())
            return valid_types

        return self.DEFAULT_VALID_CASE_TYPES

    def _extract_design_methods(self, content: str) -> list[str]:
        """Extract test design methods from guideline.

        Args:
            content: Markdown content

        Returns:
            List of design method names
        """
        methods = []

        for keyword in self.DESIGN_METHOD_KEYWORDS:
            if keyword in content.lower():
                methods.append(keyword.title())

        return methods

    def _extract_quality_criteria(self, content: str) -> list[str]:
        """Extract quality criteria from guideline.

        Args:
            content: Markdown content

        Returns:
            List of quality criteria descriptions
        """
        criteria = []

        # Look for quality-related sections
        quality_keywords = [
            "observable",
            "verifiable",
            "specific",
            "clear",
            "numbered",
            "automation",
        ]

        lines = content.split("\n")
        for line in lines:
            line_lower = line.lower()
            for keyword in quality_keywords:
                if keyword in line_lower and len(line.strip()) > 20:
                    # This line contains quality criteria
                    criteria.append(line.strip())
                    break

        return criteria

    def _extract_case_id_pattern(self, content: str) -> str:
        """Extract case ID pattern from guideline.

        Args:
            content: Markdown content

        Returns:
            Regex pattern for case ID validation
        """
        # Look for pattern examples like GUI-MODULE-001
        pattern_match = re.search(r"[A-Z]+-[A-Z]+-\d{3}", content)

        if pattern_match:
            # Return the default pattern (same format)
            return self.DEFAULT_CASE_ID_PATTERN

        return self.DEFAULT_CASE_ID_PATTERN


def parse_guidelines(guideline_path: str) -> GuidelineRules:
    """Convenience function to parse guidelines.

    Args:
        guideline_path: Path to guideline markdown file

    Returns:
        GuidelineRules dataclass
    """
    parser = GuidelineParser(guideline_path)
    return parser.parse()
