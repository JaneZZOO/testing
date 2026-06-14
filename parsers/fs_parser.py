"""FS Parser - Extract functional requirements from spec documents.

Supports multiple formats:
- Excel (.xlsx, .xls)
- CSV (.csv)
- Word (.docx)
- PDF (.pdf)

Uses LLM for intelligent extraction and structuring.
"""
import logging
from pathlib import Path
from typing import Any

from llm.client import LLMClient
from llm.prompts import SYSTEM_REQUIREMENTS_ANALYST, FS_EXTRACTION_PROMPT
from models import FSRequirement

logger = logging.getLogger(__name__)


class FSParser:
    """Parser for functional specification documents."""

    def __init__(self, llm_client: LLMClient):
        """Initialize FS parser with LLM client.

        Args:
            llm_client: LLM client for intelligent extraction
        """
        self.llm_client = llm_client

    def parse(self, file_path: str) -> list[FSRequirement]:
        """Parse a functional spec file and extract requirements.

        Args:
            file_path: Path to the spec file (Excel, CSV, Word, or PDF)

        Returns:
            List of FSRequirement objects

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file format is not supported
        """
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        # Extract raw text based on file type
        raw_text = self._extract_raw_text(path)

        if not raw_text or len(raw_text.strip()) == 0:
            logger.warning(f"No content extracted from {file_path}")
            return []

        # Use LLM to extract structured requirements
        requirements = self._extract_requirements_with_llm(raw_text, path.name)

        return requirements

    def _extract_raw_text(self, path: Path) -> str:
        """Extract raw text from file based on its type.

        Args:
            path: Path to the file

        Returns:
            Raw text content

        Raises:
            ValueError: If file format is not supported
        """
        suffix = path.suffix.lower()

        if suffix in [".xlsx", ".xls"]:
            return self._extract_from_excel(path)
        elif suffix == ".csv":
            return self._extract_from_csv(path)
        elif suffix == ".docx":
            return self._extract_from_word(path)
        elif suffix == ".pdf":
            return self._extract_from_pdf(path)
        else:
            raise ValueError(f"Unsupported file format: {suffix}")

    def _extract_from_excel(self, path: Path) -> str:
        """Extract text from Excel file.

        Args:
            path: Path to Excel file

        Returns:
            Extracted text content
        """
        try:
            import openpyxl

            wb = openpyxl.load_workbook(path, read_only=True)
            texts = []

            for sheet in wb.sheetnames:
                ws = wb[sheet]
                sheet_texts = []

                for row in ws.iter_rows(values_only=True):
                    row_text = " | ".join(
                        str(cell).strip() for cell in row if cell is not None
                    )
                    if row_text:
                        sheet_texts.append(row_text)

                if sheet_texts:
                    texts.append(f"=== Sheet: {sheet} ===")
                    texts.extend(sheet_texts)
                    texts.append("")

            wb.close()
            return "\n".join(texts)

        except ImportError:
            logger.error("openpyxl not installed. Install with: pip install openpyxl")
            return ""
        except Exception as e:
            logger.error(f"Error reading Excel file: {e}")
            return ""

    def _extract_from_csv(self, path: Path) -> str:
        """Extract text from CSV file.

        Args:
            path: Path to CSV file

        Returns:
            Extracted text content
        """
        try:
            import csv

            texts = []
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                reader = csv.reader(f)
                for row in reader:
                    row_text = " | ".join(cell.strip() for cell in row)
                    if row_text:
                        texts.append(row_text)

            return "\n".join(texts)

        except Exception as e:
            logger.error(f"Error reading CSV file: {e}")
            return ""

    def _extract_from_word(self, path: Path) -> str:
        """Extract text from Word document.

        Args:
            path: Path to Word file

        Returns:
            Extracted text content
        """
        try:
            import docx

            doc = docx.Document(path)
            texts = []

            for para in doc.paragraphs:
                if para.text.strip():
                    texts.append(para.text.strip())

            # Also extract tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = " | ".join(
                        cell.text.strip() for cell in row.cells if cell.text.strip()
                    )
                    if row_text:
                        texts.append(row_text)

            return "\n".join(texts)

        except ImportError:
            logger.error("python-docx not installed. Install with: pip install python-docx")
            return ""
        except Exception as e:
            logger.error(f"Error reading Word file: {e}")
            return ""

    def _extract_from_pdf(self, path: Path) -> str:
        """Extract text from PDF file.

        Args:
            path: Path to PDF file

        Returns:
            Extracted text content
        """
        try:
            import pdfplumber

            texts = []
            with pdfplumber.open(path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    text = page.extract_text()
                    if text:
                        texts.append(f"=== Page {page_num} ===")
                        texts.append(text.strip())
                        texts.append("")

            return "\n".join(texts)

        except ImportError:
            logger.error("pdfplumber not installed. Install with: pip install pdfplumber")
            return ""
        except Exception as e:
            logger.error(f"Error reading PDF file: {e}")
            return ""

    def _extract_requirements_with_llm(
        self, raw_text: str, source_file: str
    ) -> list[FSRequirement]:
        """Use LLM to extract structured requirements from raw text.

        Args:
            raw_text: Raw text content from the file
            source_file: Source file name

        Returns:
            List of FSRequirement objects
        """
        try:
            prompt = FS_EXTRACTION_PROMPT.format(raw_text=raw_text)

            logger.info(f"Sending {len(raw_text)} chars to LLM for requirement extraction")

            response = self.llm_client.chat_json(SYSTEM_REQUIREMENTS_ANALYST, prompt)

            requirements = []
            req_list = response.get("requirements", [])

            for req_data in req_list:
                try:
                    requirement = FSRequirement(
                        id=req_data.get("id", ""),
                        title=req_data.get("title", ""),
                        description=req_data.get("description", ""),
                        keywords=req_data.get("keywords", []),
                        source_file=source_file,
                    )
                    requirements.append(requirement)
                except Exception as e:
                    logger.warning(f"Failed to parse requirement: {e}")
                    continue

            logger.info(f"Extracted {len(requirements)} requirements from {source_file}")
            return requirements

        except Exception as e:
            logger.error(f"LLM extraction failed: {e}")
            return []


def parse_fs(file_path: str, llm_client: LLMClient) -> list[FSRequirement]:
    """Convenience function to parse FS file.

    Args:
        file_path: Path to the spec file
        llm_client: LLM client

    Returns:
        List of FSRequirement objects
    """
    parser = FSParser(llm_client)
    return parser.parse(file_path)
