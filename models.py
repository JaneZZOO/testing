# tc_refresh/models.py
"""Shared dataclasses used across the pipeline."""

from dataclasses import dataclass, field


@dataclass
class FSRequirement:
    """A single functional requirement extracted from a spec document."""
    id: str                     # auto-generated: "FS-001", "FS-002", ...
    section: str                # e.g., "3.2 Login Module"
    title: str                  # requirement title
    description: str            # full requirement text
    source_file: str            # which file it came from
    source_location: str        # sheet name + row, or page number
    keywords: list[str] = field(default_factory=list)


@dataclass
class TestCase:
    """A single test case, either from an existing file or generated."""
    id: str                     # existing ID or auto-generated
    title: str
    preconditions: str
    steps: list[str]
    expected_result: str
    case_type: str              # Functional / UI / Boundary / Exception / Compatibility
    priority: str               # P0 / P1 / P2 / P3
    input_data: str = ""
    test_environment: str = ""
    test_item: str = ""         # feature module or page
    # Tracking fields (filled by pipeline stages)
    source_file: str = ""
    matched_fs_ids: list[str] = field(default_factory=list)
    format_issues: list[str] = field(default_factory=list)
    is_generated: bool = False


@dataclass
class CoverageDetail:
    """Coverage status for a single FS requirement."""
    requirement_id: str
    requirement_title: str
    matched_case_ids: list[str]
    status: str                 # "covered" | "partial" | "gap"
    notes: str = ""


@dataclass
class CoverageResult:
    """Aggregate coverage analysis result."""
    total_requirements: int
    covered_requirements: int
    partial_requirements: int
    uncovered_requirements: int
    coverage_rate: float        # covered / total * 100
    details: list[CoverageDetail] = field(default_factory=list)


@dataclass
class FormatIssue:
    """A single format compliance issue found in a test case."""
    case_id: str
    field: str
    issue_type: str             # "missing" | "invalid_format" | "vague" | "incomplete" | "not_automation_ready"
    severity: str               # "high" | "medium" | "low"
    description: str
    auto_fixable: bool
    suggested_fix: str = ""
    llm_score: float | None = None


@dataclass
class FormatCheckResult:
    """Aggregate format check result."""
    total_cases: int
    passed: int
    issues_found: int
    auto_fixable: int
    manual_fix_needed: int
    details: list[FormatIssue] = field(default_factory=list)


@dataclass
class GuidelineRules:
    """Structured rules extracted from the test design guideline document."""
    required_fields: list[str] = field(default_factory=list)
    optional_fields: list[str] = field(default_factory=list)
    valid_priorities: list[str] = field(default_factory=lambda: ["P0", "P1", "P2", "P3"])
    valid_case_types: list[str] = field(default_factory=lambda: [
        "Functional", "UI", "Compatibility", "Boundary", "Exception"
    ])
    case_id_pattern: str = r"^[A-Z]+-[A-Z]+-\d{3}$"
    design_methods: list[str] = field(default_factory=list)
    quality_criteria: list[str] = field(default_factory=list)
    raw_text: str = ""          # full guideline text for LLM context


@dataclass
class PipelineState:
    """Holds all intermediate data as the pipeline runs."""
    requirements: list[FSRequirement] = field(default_factory=list)
    test_cases: list[TestCase] = field(default_factory=list)
    guidelines: GuidelineRules | None = None
    coverage_result: CoverageResult | None = None
    format_result: FormatCheckResult | None = None
    generated_cases: list[TestCase] = field(default_factory=list)
    auto_fixed_count: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)