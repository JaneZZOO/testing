"""Tests for test case parser."""
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from parsers.case_parser import CaseParser, parse_cases
from models import TestCase


class TestCaseParser:
    """Tests for CaseParser class."""

    def test_init_with_llm_client(self):
        """Should initialize with LLM client."""
        mock_llm = Mock()
        parser = CaseParser(mock_llm)

        assert parser.llm_client is mock_llm

    def test_parse_file_not_found_raises(self):
        """Should raise FileNotFoundError if file doesn't exist."""
        mock_llm = Mock()
        parser = CaseParser(mock_llm)

        with pytest.raises(FileNotFoundError):
            parser.parse("/nonexistent/file.xlsx")

    def test_parse_unsupported_format_raises(self):
        """Should raise ValueError for unsupported file format."""
        mock_llm = Mock()
        parser = CaseParser(mock_llm)

        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"test content")
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Unsupported file format"):
                parser.parse(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_parse_csv_file(self):
        """Should parse CSV file and extract test cases."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "TC-001",
                    "title": "Login with valid credentials",
                    "preconditions": "User account exists",
                    "steps": ["1. Enter username", "2. Enter password", "3. Click login"],
                    "expected_result": "User is redirected to dashboard",
                    "test_type": "Functional",
                    "priority": "P0",
                    "input_data": "username: test, password: Pass123",
                    "test_environment": "Chrome, Windows",
                }
            ]
        }

        parser = CaseParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("ID,Title,Steps,Expected\n")
            f.write("TC-001,Login test,Enter username then password,Redirected to dashboard\n")
            temp_path = f.name

        try:
            cases = parser.parse(temp_path)

            assert len(cases) == 1
            assert cases[0].id == "TC-001"
            assert cases[0].title == "Login with valid credentials"
            assert len(cases[0].steps) == 3
            assert cases[0].priority == "P0"
            assert cases[0].source_file == Path(temp_path).name
            assert cases[0].is_generated is False
        finally:
            Path(temp_path).unlink()

    def test_parse_empty_file_returns_empty_list(self):
        """Should return empty list for empty file."""
        mock_llm = Mock()
        parser = CaseParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            temp_path = f.name

        try:
            cases = parser.parse(temp_path)

            assert cases == []
            assert not mock_llm.chat_json.called
        finally:
            Path(temp_path).unlink()

    def test_parse_llm_failure_returns_empty_list(self):
        """Should return empty list if LLM extraction fails."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = Exception("LLM error")

        parser = CaseParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("ID,Title,Steps,Expected\n")
            f.write("TC-001,Test,Steps,Result\n")
            temp_path = f.name

        try:
            cases = parser.parse(temp_path)

            assert cases == []
        finally:
            Path(temp_path).unlink()

    def test_parse_excel_file(self):
        """Should parse Excel file and extract test cases."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "TC-001",
                    "title": "Test Case",
                    "preconditions": "None",
                    "steps": ["1. Do something"],
                    "expected_result": "Result",
                    "test_type": "Functional",
                    "priority": "P1",
                }
            ]
        }

        parser = CaseParser(mock_llm)

        try:
            import openpyxl

            wb = openpyxl.Workbook()
            ws = wb.active
            ws["A1"] = "ID"
            ws["B1"] = "Title"
            ws["A2"] = "TC-001"
            ws["B2"] = "Test case title"
            wb.save("test_cases.xlsx")

            cases = parser.parse("test_cases.xlsx")

            assert len(cases) == 1
            assert mock_llm.chat_json.called

        except ImportError:
            pytest.skip("openpyxl not installed")
        finally:
            Path("test_cases.xlsx").unlink(missing_ok=True)

    def test_steps_parsed_as_list(self):
        """Should parse steps as a list even if LLM returns a string."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "TC-001",
                    "title": "Test",
                    "preconditions": "None",
                    "steps": "1. Step one\n2. Step two\n3. Step three",
                    "expected_result": "Result",
                    "test_type": "Functional",
                    "priority": "P2",
                }
            ]
        }

        parser = CaseParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("data\n")
            temp_path = f.name

        try:
            cases = parser.parse(temp_path)

            assert len(cases) == 1
            assert isinstance(cases[0].steps, list)
            assert len(cases[0].steps) == 3
        finally:
            Path(temp_path).unlink()

    def test_missing_fields_get_defaults(self):
        """Should use defaults for missing optional fields."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "TC-001",
                    "title": "Test",
                    "preconditions": "",
                    "steps": ["1. Step"],
                    "expected_result": "",
                    # test_type and priority missing
                }
            ]
        }

        parser = CaseParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("data\n")
            temp_path = f.name

        try:
            cases = parser.parse(temp_path)

            assert len(cases) == 1
            assert cases[0].case_type == "Functional"  # default
            assert cases[0].priority == "P2"  # default
            assert cases[0].input_data == ""
            assert cases[0].test_environment == ""
        finally:
            Path(temp_path).unlink()

    def test_source_file_set_correctly(self):
        """Should set source_file correctly."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "test_cases": [
                {
                    "id": "TC-001",
                    "title": "Test",
                    "preconditions": "",
                    "steps": ["1. Step"],
                    "expected_result": "",
                    "test_type": "Functional",
                    "priority": "P1",
                }
            ]
        }

        parser = CaseParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("data\n")
            temp_path = f.name

        try:
            cases = parser.parse(temp_path)
            assert cases[0].source_file == Path(temp_path).name
        finally:
            Path(temp_path).unlink()


def test_parse_cases_convenience_function():
    """Test the convenience function."""
    mock_llm = Mock()
    mock_llm.chat_json.return_value = {
        "test_cases": [
            {
                "id": "TC-001",
                "title": "Test",
                "preconditions": "",
                "steps": ["1. Step"],
                "expected_result": "",
                "test_type": "Functional",
                "priority": "P1",
            }
        ]
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("data\n")
        temp_path = f.name

    try:
        cases = parse_cases(temp_path, mock_llm)
        assert len(cases) == 1
    finally:
        Path(temp_path).unlink()
