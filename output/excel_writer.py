"""Excel Writer - Write refreshed test cases to Excel file.

Generates an Excel file with three sheets:
1. Refreshed Cases: All test cases (original + generated)
2. Generated Drafts: Only newly generated test cases
3. Changes Log: Format issues and auto-fixes applied
"""
import logging
from pathlib import Path
from typing import Any

from models import TestCase, FormatIssue

logger = logging.getLogger(__name__)

# Column headers for test case sheets
TESTCASE_HEADERS = [
    "Case ID",
    "Test Item",
    "Case Title",
    "Preconditions",
    "Test Steps",
    "Input Data",
    "Expected Result",
    "Case Type",
    "Priority",
    "Test Environment",
    "Source",
    "Notes",
]

# Column headers for changes log
CHANGES_HEADERS = [
    "Case ID",
    "Field",
    "Issue Type",
    "Severity",
    "Description",
    "Auto-Fixed",
    "Suggested Fix",
]


class ExcelWriter:
    """Write test cases and format issues to Excel file."""

    def __init__(self, output_path: str):
        """Initialize Excel writer.

        Args:
            output_path: Path to output Excel file
        """
        self.output_path = output_path

    def write(
        self,
        all_cases: list[TestCase],
        generated_cases: list[TestCase],
        format_issues: list[FormatIssue],
    ) -> str:
        """Write test cases and issues to Excel file.

        Args:
            all_cases: All test cases (original + generated)
            generated_cases: Only generated test cases
            format_issues: Format issues found

        Returns:
            Path to the written Excel file
        """
        try:
            import openpyxl
            from openpyxl.styles import Font, PatternFill, Alignment
        except ImportError:
            logger.error("openpyxl not installed. Install with: pip install openpyxl")
            raise

        logger.info(f"Writing Excel output to {self.output_path}")

        # Ensure output directory exists
        output_dir = Path(self.output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()

        # Create sheets
        ws_refreshed = wb.active
        ws_refreshed.title = "Refreshed Cases"

        ws_generated = wb.create_sheet("Generated Drafts")
        ws_changes = wb.create_sheet("Changes Log")

        # Write headers
        self._write_headers(ws_refreshed, TESTCASE_HEADERS)
        self._write_headers(ws_generated, TESTCASE_HEADERS)
        self._write_headers(ws_changes, CHANGES_HEADERS)

        # Write data
        self._write_test_cases(ws_refreshed, all_cases)
        self._write_test_cases(ws_generated, generated_cases)
        self._write_format_issues(ws_changes, format_issues)

        # Auto-adjust column widths
        self._adjust_column_widths(ws_refreshed, TESTCASE_HEADERS)
        self._adjust_column_widths(ws_generated, TESTCASE_HEADERS)
        self._adjust_column_widths(ws_changes, CHANGES_HEADERS)

        # Save workbook
        wb.save(self.output_path)

        logger.info(
            f"Excel file saved: {len(all_cases)} cases, "
            f"{len(generated_cases)} generated, {len(format_issues)} issues"
        )

        return self.output_path

    def _write_headers(self, ws: Any, headers: list[str]) -> None:
        """Write header row to worksheet.

        Args:
            ws: Openpyxl worksheet
            headers: List of header names
        """
        from openpyxl.styles import Font, PatternFill

        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")

        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill

    def _write_test_cases(self, ws: Any, test_cases: list[TestCase]) -> None:
        """Write test cases to worksheet.

        Args:
            ws: Openpyxl worksheet
            test_cases: List of test cases to write
        """
        from openpyxl.styles import PatternFill, Alignment

        generated_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")
        wrap_alignment = Alignment(wrap_text=True, vertical="top")

        for row_idx, tc in enumerate(test_cases, start=2):
            # Format steps as numbered list
            steps_text = "\n".join(tc.steps) if tc.steps else ""

            # Format notes (any format issues)
            notes = "; ".join(tc.format_issues) if tc.format_issues else ""

            # Source indicator
            source = "Generated" if tc.is_generated else "Original"

            row_data = [
                tc.id,
                tc.test_item,
                tc.title,
                tc.preconditions,
                steps_text,
                tc.input_data,
                tc.expected_result,
                tc.case_type,
                tc.priority,
                tc.test_environment,
                source,
                notes,
            ]

            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = wrap_alignment

                # Highlight generated cases
                if tc.is_generated:
                    cell.fill = generated_fill

    def _write_format_issues(self, ws: Any, format_issues: list[FormatIssue]) -> None:
        """Write format issues to changes log worksheet.

        Args:
            ws: Openpyxl worksheet
            format_issues: List of format issues
        """
        from openpyxl.styles import Alignment

        wrap_alignment = Alignment(wrap_text=True, vertical="top")

        for row_idx, issue in enumerate(format_issues, start=2):
            row_data = [
                issue.case_id,
                issue.field,
                issue.issue_type,
                issue.severity,
                issue.description,
                "Yes" if issue.auto_fixable else "No",
                issue.suggested_fix,
            ]

            for col_idx, value in enumerate(row_data, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = wrap_alignment

    def _adjust_column_widths(self, ws: Any, headers: list[str]) -> None:
        """Auto-adjust column widths based on content.

        Args:
            ws: Openpyxl worksheet
            headers: List of headers
        """
        from openpyxl.utils import get_column_letter

        # Set reasonable default widths
        default_widths = {
            "Case ID": 15,
            "Test Item": 20,
            "Case Title": 40,
            "Preconditions": 30,
            "Test Steps": 50,
            "Input Data": 25,
            "Expected Result": 40,
            "Case Type": 15,
            "Priority": 10,
            "Test Environment": 20,
            "Source": 12,
            "Notes": 30,
            "Field": 15,
            "Issue Type": 20,
            "Severity": 12,
            "Description": 40,
            "Auto-Fixed": 12,
            "Suggested Fix": 40,
        }

        for col_idx, header in enumerate(headers, start=1):
            width = default_widths.get(header, 20)
            col_letter = get_column_letter(col_idx)
            ws.column_dimensions[col_letter].width = width


def write_excel(
    output_path: str,
    all_cases: list[TestCase],
    generated_cases: list[TestCase],
    format_issues: list[FormatIssue],
) -> str:
    """Convenience function to write Excel output.

    Args:
        output_path: Path to output Excel file
        all_cases: All test cases
        generated_cases: Generated test cases
        format_issues: Format issues

    Returns:
        Path to written Excel file
    """
    writer = ExcelWriter(output_path)
    return writer.write(all_cases, generated_cases, format_issues)
