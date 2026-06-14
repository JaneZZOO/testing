"""Tests for report writer."""
import tempfile
from pathlib import Path

import pytest
import sys

sys.path.insert(0, str(Path(__file__).parent.parent))

from output.report import ReportWriter, write_report
from models import CoverageResult, CoverageDetail, FormatCheckResult, FormatIssue


def make_coverage_result() -> CoverageResult:
    """Create a test coverage result."""
    return CoverageResult(
        total_requirements=5,
        covered_requirements=3,
        partial_requirements=1,
        uncovered_requirements=1,
        coverage_rate=60.0,
        details=[
            CoverageDetail(
                requirement_id="FS-001",
                requirement_title="User Login",
                matched_case_ids=["TC-001", "TC-002"],
                status="covered",
                notes="Well covered with positive and negative cases",
            ),
            CoverageDetail(
                requirement_id="FS-002",
                requirement_title="User Registration",
                matched_case_ids=["TC-003"],
                status="partial",
                notes="Missing boundary testing for input validation",
            ),
            CoverageDetail(
                requirement_id="FS-003",
                requirement_title="Password Reset",
                matched_case_ids=[],
                status="gap",
                notes="No test cases found",
            ),
        ],
    )


def make_format_result() -> FormatCheckResult:
    """Create a test format check result."""
    return FormatCheckResult(
        total_cases=10,
        passed=8,
        issues_found=2,
        auto_fixable=1,
        manual_fix_needed=1,
        details=[
            FormatIssue(
                case_id="TC-001",
                field="Steps",
                issue_type="not_numbered",
                severity="low",
                description="Test steps are not numbered",
                auto_fixable=True,
            ),
            FormatIssue(
                case_id="TC-002",
                field="Expected Result",
                issue_type="vague",
                severity="high",
                description="Expected result is too vague to verify",
                auto_fixable=False,
            ),
        ],
    )


class TestReportWriter:
    """Tests for ReportWriter class."""

    def test_init(self):
        """Should initialize with output path."""
        writer = ReportWriter("/tmp/report.md")
        assert writer.output_path == "/tmp/report.md"

    def test_write_basic_report(self):
        """Should write a basic coverage report."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            result = writer.write(make_coverage_result())

            assert result == str(output_path)
            assert output_path.exists()

            content = output_path.read_text()
            assert "# Test Case Coverage Report" in content
            assert "Total Requirements:** 5" in content
            assert "Covered:** 3" in content
            assert "60.0%" in content

    def test_write_report_with_format_result(self):
        """Should write a report including format compliance."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            result = writer.write(make_coverage_result(), make_format_result())

            content = output_path.read_text()
            assert "## Format Compliance" in content
            assert "Total Test Cases:** 10" in content
            assert "Issues Found:** 2" in content

    def test_report_contains_covered_requirements(self):
        """Should list covered requirements in report."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            writer.write(make_coverage_result())

            content = output_path.read_text()
            assert "### ✅ Covered Requirements" in content
            assert "FS-001" in content
            assert "User Login" in content
            assert "TC-001" in content

    def test_report_contains_partial_coverage(self):
        """Should list partial coverage requirements."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            writer.write(make_coverage_result())

            content = output_path.read_text()
            assert "### ⚠️ Partial Coverage" in content
            assert "FS-002" in content
            assert "Missing boundary testing" in content

    def test_report_contains_gaps(self):
        """Should list coverage gaps."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            writer.write(make_coverage_result())

            content = output_path.read_text()
            assert "### ❌ Coverage Gaps" in content
            assert "FS-003" in content
            assert "Password Reset" in content

    def test_report_contains_format_issues(self):
        """Should list format issues in report."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            writer.write(make_coverage_result(), make_format_result())

            content = output_path.read_text()
            assert "## Format Issues" in content
            assert "TC-001" in content
            assert "not_numbered" in content

    def test_report_contains_recommendations(self):
        """Should include recommendations section."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            writer.write(make_coverage_result(), make_format_result())

            content = output_path.read_text()
            assert "## Recommendations" in content

    def test_creates_output_directory(self):
        """Should create output directory if it doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "subdir" / "report.md"
            writer = ReportWriter(str(output_path))

            writer.write(make_coverage_result())

            assert output_path.exists()

    def test_empty_coverage_result(self):
        """Should handle empty coverage result."""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "report.md"
            writer = ReportWriter(str(output_path))

            empty_result = CoverageResult(
                total_requirements=0,
                covered_requirements=0,
                partial_requirements=0,
                uncovered_requirements=0,
                coverage_rate=0.0,
                details=[],
            )

            writer.write(empty_result)

            content = output_path.read_text()
            assert "Total Requirements:** 0" in content


def test_write_report_convenience_function():
    """Test the convenience function."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = Path(tmpdir) / "report.md"

        result = write_report(
            str(output_path),
            make_coverage_result(),
            make_format_result(),
        )

        assert result == str(output_path)
        assert output_path.exists()
