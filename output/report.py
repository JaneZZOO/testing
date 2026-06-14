"""Coverage Report Writer - Generate markdown coverage reports.

Generates a detailed coverage report including:
- Summary statistics
- Coverage details by requirement
- Format compliance summary
- Gaps and recommendations
"""
import logging
from datetime import datetime
from pathlib import Path
from typing import Any

from models import CoverageResult, CoverageDetail, FormatCheckResult, FormatIssue

logger = logging.getLogger(__name__)


class ReportWriter:
    """Generate markdown coverage reports."""

    def __init__(self, output_path: str):
        """Initialize report writer.

        Args:
            output_path: Path to output markdown file
        """
        self.output_path = output_path

    def write(
        self,
        coverage_result: CoverageResult,
        format_result: FormatCheckResult = None,
    ) -> str:
        """Write coverage report to markdown file.

        Args:
            coverage_result: Coverage analysis result
            format_result: Format check result (optional)

        Returns:
            Path to the written report file
        """
        logger.info(f"Writing coverage report to {self.output_path}")

        # Ensure output directory exists
        output_dir = Path(self.output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        lines = []

        # Header
        lines.append("# Test Case Coverage Report")
        lines.append("")
        lines.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # Summary section
        lines.append("## Summary")
        lines.append("")
        lines.append(f"- **Total Requirements:** {coverage_result.total_requirements}")
        lines.append(f"- **Covered:** {coverage_result.covered_requirements} ({coverage_result.coverage_rate:.1f}%)")
        lines.append(f"- **Partial:** {coverage_result.partial_requirements}")
        lines.append(f"- **Gaps:** {coverage_result.uncovered_requirements}")
        lines.append("")

        # Format compliance section
        if format_result:
            lines.append("## Format Compliance")
            lines.append("")
            lines.append(f"- **Total Test Cases:** {format_result.total_cases}")
            lines.append(f"- **Passed:** {format_result.passed}")
            lines.append(f"- **Issues Found:** {format_result.issues_found}")
            if format_result.auto_fixable > 0:
                lines.append(f"  - Auto-fixable: {format_result.auto_fixable}")
            if format_result.manual_fix_needed > 0:
                lines.append(f"  - Manual fix needed: {format_result.manual_fix_needed}")
            lines.append("")

        # Coverage details section
        lines.append("## Coverage Details")
        lines.append("")

        # Covered requirements
        covered = [d for d in coverage_result.details if d.status == "covered"]
        if covered:
            lines.append("### ✅ Covered Requirements")
            lines.append("")
            lines.append("| Requirement ID | Title | Test Cases | Notes |")
            lines.append("|---------------|-------|------------|-------|")
            for detail in covered:
                cases = ", ".join(detail.matched_case_ids) if detail.matched_case_ids else "None"
                lines.append(f"| {detail.requirement_id} | {detail.requirement_title} | {cases} | {detail.notes} |")
            lines.append("")

        # Partial coverage
        partial = [d for d in coverage_result.details if d.status == "partial"]
        if partial:
            lines.append("### ⚠️ Partial Coverage")
            lines.append("")
            lines.append("| Requirement ID | Title | Test Cases | Missing Coverage |")
            lines.append("|---------------|-------|------------|-----------------|")
            for detail in partial:
                cases = ", ".join(detail.matched_case_ids) if detail.matched_case_ids else "None"
                lines.append(f"| {detail.requirement_id} | {detail.requirement_title} | {cases} | {detail.notes} |")
            lines.append("")

        # Gaps
        gaps = [d for d in coverage_result.details if d.status == "gap"]
        if gaps:
            lines.append("### ❌ Coverage Gaps")
            lines.append("")
            lines.append("| Requirement ID | Title | Notes |")
            lines.append("|---------------|-------|-------|")
            for detail in gaps:
                lines.append(f"| {detail.requirement_id} | {detail.requirement_title} | {detail.notes} |")
            lines.append("")

        # Format issues section
        if format_result and format_result.details:
            lines.append("## Format Issues")
            lines.append("")
            lines.append("| Case ID | Field | Issue Type | Severity | Description |")
            lines.append("|---------|-------|------------|----------|-------------|")
            for issue in format_result.details:
                lines.append(
                    f"| {issue.case_id} | {issue.field} | {issue.issue_type} | "
                    f"{issue.severity} | {issue.description[:80]}{'...' if len(issue.description) > 80 else ''} |"
                )
            lines.append("")

        # Recommendations
        lines.append("## Recommendations")
        lines.append("")

        if coverage_result.uncovered_requirements > 0:
            lines.append(f"1. **Generate test cases for {coverage_result.uncovered_requirements} uncovered requirements**")
            lines.append("   - Use equivalence partitioning and boundary value analysis for input validation requirements")
            lines.append("   - Use scenario method for multi-step workflows")
            lines.append("")

        if coverage_result.partial_requirements > 0:
            lines.append(f"2. **Improve coverage for {coverage_result.partial_requirements} partially covered requirements**")
            lines.append("   - Add negative test cases for error handling scenarios")
            lines.append("   - Add boundary test cases for input validation")
            lines.append("")

        if format_result and format_result.manual_fix_needed > 0:
            lines.append(f"3. **Manually review {format_result.manual_fix_needed} format issues**")
            lines.append("   - Update vague expected results to be more specific and verifiable")
            lines.append("   - Add specific input data values")
            lines.append("")

        # Write file
        content = "\n".join(lines)
        Path(self.output_path).write_text(content, encoding="utf-8")

        logger.info(f"Coverage report written to {self.output_path}")

        return self.output_path


def write_report(
    output_path: str,
    coverage_result: CoverageResult,
    format_result: FormatCheckResult = None,
) -> str:
    """Convenience function to write coverage report.

    Args:
        output_path: Path to output markdown file
        coverage_result: Coverage analysis result
        format_result: Format check result (optional)

    Returns:
        Path to written report file
    """
    writer = ReportWriter(output_path)
    return writer.write(coverage_result, format_result)
