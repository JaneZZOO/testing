"""Tests for FS parser."""
import tempfile
from pathlib import Path
from unittest.mock import Mock, MagicMock

import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from parsers.fs_parser import FSParser, parse_fs
from models import FSRequirement


class TestFSParser:
    """Tests for FSParser class."""

    def test_init_with_llm_client(self):
        """Should initialize with LLM client."""
        mock_llm = Mock()
        parser = FSParser(mock_llm)

        assert parser.llm_client is mock_llm

    def test_parse_file_not_found_raises(self):
        """Should raise FileNotFoundError if file doesn't exist."""
        mock_llm = Mock()
        parser = FSParser(mock_llm)

        with pytest.raises(FileNotFoundError):
            parser.parse("/nonexistent/file.xlsx")

    def test_parse_unsupported_format_raises(self):
        """Should raise ValueError for unsupported file format."""
        mock_llm = Mock()
        parser = FSParser(mock_llm)

        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"test content")
            temp_path = f.name

        try:
            with pytest.raises(ValueError, match="Unsupported file format"):
                parser.parse(temp_path)
        finally:
            Path(temp_path).unlink()

    def test_parse_excel_file(self):
        """Should parse Excel file and extract requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "requirements": [
                {
                    "id": "FS-001",
                    "title": "User Login",
                    "description": "System shall authenticate users",
                    "keywords": ["login", "authentication"],
                }
            ]
        }

        parser = FSParser(mock_llm)

        # Create a minimal Excel file
        try:
            import openpyxl

            wb = openpyxl.Workbook()
            ws = wb.active
            ws["A1"] = "ID"
            ws["B1"] = "Requirement"
            ws["A2"] = "FS-001"
            ws["B2"] = "User shall be able to login"
            wb.save("test_spec.xlsx")

            requirements = parser.parse("test_spec.xlsx")

            assert len(requirements) == 1
            assert requirements[0].id == "FS-001"
            assert requirements[0].title == "User Login"
            assert "login" in requirements[0].keywords

            # Verify LLM was called
            assert mock_llm.chat_json.called

        except ImportError:
            pytest.skip("openpyxl not installed")
        finally:
            Path("test_spec.xlsx").unlink(missing_ok=True)

    def test_parse_csv_file(self):
        """Should parse CSV file and extract requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "requirements": [
                {
                    "id": "FS-001",
                    "title": "Test Requirement",
                    "description": "Test description",
                    "keywords": ["test"],
                }
            ]
        }

        parser = FSParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("ID,Requirement\n")
            f.write("FS-001,Test requirement\n")
            temp_path = f.name

        try:
            requirements = parser.parse(temp_path)

            assert len(requirements) == 1
            assert mock_llm.chat_json.called
        finally:
            Path(temp_path).unlink()

    def test_parse_empty_file_returns_empty_list(self):
        """Should return empty list for empty file."""
        mock_llm = Mock()
        parser = FSParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            temp_path = f.name

        try:
            requirements = parser.parse(temp_path)

            assert requirements == []
            # LLM should not be called for empty content
            assert not mock_llm.chat_json.called
        finally:
            Path(temp_path).unlink()

    def test_parse_llm_failure_returns_empty_list(self):
        """Should return empty list if LLM extraction fails."""
        mock_llm = Mock()
        mock_llm.chat_json.side_effect = Exception("LLM error")

        parser = FSParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("ID,Requirement\n")
            f.write("FS-001,Test\n")
            temp_path = f.name

        try:
            requirements = parser.parse(temp_path)

            assert requirements == []
        finally:
            Path(temp_path).unlink()

    def test_parse_word_file(self):
        """Should parse Word file and extract requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "requirements": [
                {
                    "id": "FS-001",
                    "title": "Test",
                    "description": "Test",
                    "keywords": [],
                }
            ]
        }

        parser = FSParser(mock_llm)

        try:
            import docx

            doc = docx.Document()
            doc.add_paragraph("Test requirement")
            doc.save("test_spec.docx")

            requirements = parser.parse("test_spec.docx")

            assert len(requirements) == 1
            assert mock_llm.chat_json.called

        except ImportError:
            pytest.skip("python-docx not installed")
        finally:
            Path("test_spec.docx").unlink(missing_ok=True)

    def test_parse_pdf_file(self):
        """Should parse PDF file and extract requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "requirements": [
                {
                    "id": "FS-001",
                    "title": "Test",
                    "description": "Test",
                    "keywords": [],
                }
            ]
        }

        parser = FSParser(mock_llm)

        # PDF testing requires actual PDF file, skip for now
        pytest.skip("PDF extraction test requires actual PDF file")

    def test_source_file_set_correctly(self):
        """Should set source_file correctly in extracted requirements."""
        mock_llm = Mock()
        mock_llm.chat_json.return_value = {
            "requirements": [
                {
                    "id": "FS-001",
                    "title": "Test",
                    "description": "Test",
                    "keywords": [],
                }
            ]
        }

        parser = FSParser(mock_llm)

        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write("ID,Requirement\n")
            f.write("FS-001,Test\n")
            temp_path = f.name

        try:
            requirements = parser.parse(temp_path)

            assert requirements[0].source_file == Path(temp_path).name
        finally:
            Path(temp_path).unlink()


def test_parse_fs_convenience_function():
    """Test the convenience function."""
    mock_llm = Mock()
    mock_llm.chat_json.return_value = {
        "requirements": [
            {
                "id": "FS-001",
                "title": "Test",
                "description": "Test",
                "keywords": [],
            }
        ]
    }

    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False, encoding="utf-8") as f:
        f.write("ID,Requirement\n")
        f.write("FS-001,Test\n")
        temp_path = f.name

    try:
        requirements = parse_fs(temp_path, mock_llm)

        assert len(requirements) == 1
    finally:
        Path(temp_path).unlink()
