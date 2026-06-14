"""Test Case Parser - Extract test cases from test case files.

Supports multiple formats:
- Excel (.xlsx, .xls)
- CSV (.csv)
- Word (.docx)
- PDF (.pdf)

Uses LLM for intelligent extraction and structuring.
Reuses text extraction from fs_parser.
"""
import logging
from pathlib import Path
from typing import Any

from llm.client import LLMClient
from llm.prompts import SYSTEM_TEST_DESIGNER, TESTCASE_EXTRACTION_PROMPT
from models import TestCase
from parsers.fs_parser import FSParser

logger = logging.getLogger(__name__)


class CaseParser:
    """Parser for test case files."""

    def __init__(self, llm_client: LLMClient):
        """Initialize case parser with LLM client.

        Args:
            llm_client: LLM client for intelligent extraction
        """
        self.llm_client = llm_client
        # Reuse FSParser for text extraction
        self._fs_parser = FSParser(llm_client)

    def parse(self, file_path: str) -> list[TestCase]:
        """Parse a test case file and extract test cases.

        Args:
            file_path: Path to the test case file (Excel, CSV, Word, or PDF)

        Returns:
            List of TestCase objects

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is not supported
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Extract raw text using the shared extraction logic
        raw_text = self._fs_parser._extract_raw_text(path)

        if not raw_text or len(raw_text.strip()) == 0:
            logger.warning(f"No content extracted from {file_path}")
            return []

        # Use LLM to extract structured test cases
        test_cases = self._extract_cases_with_llm(raw_text, path.name)

        return test_cases

    def _extract_cases_with_llm(
        self, raw_text: str, source_file: str
    ) -> list[TestCase]:
        """Use LLM to extract structured test cases from raw text.

        Args:
            raw_text: Raw text content from the file
            source_file: Source file name

        Returns:
            List of TestCase objects
        """
        try:
            prompt = TESTCASE_EXTRACTION_PROMPT.format(raw_text=raw_text)

            logger.info(f"Sending {len(raw_text)} chars to LLM for test case extraction")

            response = self.llm_client.chat_json(SYSTEM_TEST_DESIGNER, prompt)

            test_cases = []
            case_list = response.get("test_cases", [])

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
                        source_file=source_file,
                        is_generated=False,
                    )
                    test_cases.append(tc)
                except Exception as e:
                    logger.warning(f"Failed to parse test case: {e}")
                    continue

            logger.info(f"Extracted {len(test_cases)} test cases from {source_file}")
            return test_cases

        except Exception as e:
            logger.error(f"LLM test case extraction failed: {e}")
            return []


def parse_cases(file_path: str, llm_client: LLMClient) -> list[TestCase]:
    """Convenience function to parse test case file.

    Args:
        file_path: Path to the test case file
        llm_client: LLM client

    Returns:
        List of TestCase objects
    """
    parser = CaseParser(llm_client)
    return parser.parse(file_path)
