"""Tests for case formatter."""
from unittest.mock import Mock

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from formatter.case_formatter import CaseFormatter


class TestCaseFormatter:
    """Tests for case formatter."""

    def test_format_case(self):
        """Should format a test case correctly."""
        tc = make_testcase()
        formatted = tc.format()

        assert isinstance(formatted, str)
        assert "Test Case" in formatted


def make_testcase():
    """Create a test TestCase."""
    from models import TestCase

    return TestCase(
        title="Test Case",
        preconditions="None",
        steps=["1. Step 1"],
        expected_result="Result",
        case_type="Functional",
        priority="P1",
    )
