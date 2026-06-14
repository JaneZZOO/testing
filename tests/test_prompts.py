"""Tests for LLM prompt templates."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from llm.prompts import (
    SYSTEM_QA_ANALYST,
    SYSTEM_TEST_DESIGNER,
    SYSTEM_REQUIREMENTS_ANALYST,
    FS_EXTRACTION_PROMPT,
    TESTCASE_EXTRACTION_PROMPT,
    MATCHING_PROMPT,
    COVERAGE_QUALITY_PROMPT,
    FORMAT_QUALITY_PROMPT,
    TESTCASE_GENERATION_PROMPT,
    FORMAT_FIX_PROMPT,
)


class TestPromptTemplates:
    """Tests for prompt template strings."""

    def test_system_prompts_exist(self):
        """All system prompts should be non-empty strings."""
        assert isinstance(SYSTEM_QA_ANALYST, str)
        assert len(SYSTEM_QA_ANALYST) > 0
        assert isinstance(SYSTEM_TEST_DESIGNER, str)
        assert len(SYSTEM_TEST_DESIGNER) > 0
        assert isinstance(SYSTEM_REQUIREMENTS_ANALYST, str)
        assert len(SYSTEM_REQUIREMENTS_ANALYST) > 0

    def test_fs_extraction_prompt_has_placeholder(self):
        """FS extraction prompt should have {raw_text} placeholder."""
        assert "{raw_text}" in FS_EXTRACTION_PROMPT
        # Should be formatable
        result = FS_EXTRACTION_PROMPT.format(raw_text="test content")
        assert "test content" in result

    def test_testcase_extraction_prompt_has_placeholder(self):
        """Test case extraction prompt should have {raw_text} placeholder."""
        assert "{raw_text}" in TESTCASE_EXTRACTION_PROMPT
        result = TESTCASE_EXTRACTION_PROMPT.format(raw_text="test content")
        assert "test content" in result

    def test_matching_prompt_has_placeholders(self):
        """Matching prompt should have requirements and testcases placeholders."""
        assert "{requirements_json}" in MATCHING_PROMPT
        assert "{testcases_json}" in MATCHING_PROMPT
        assert "{min_confidence}" in MATCHING_PROMPT
        result = MATCHING_PROMPT.format(
            requirements_json="{}", testcases_json="{}", min_confidence=0.7
        )
        assert "0.7" in result

    def test_coverage_quality_prompt_has_placeholders(self):
        """Coverage quality prompt should have requirement and testcases placeholders."""
        assert "{requirement_json}" in COVERAGE_QUALITY_PROMPT
        assert "{testcases_json}" in COVERAGE_QUALITY_PROMPT
        result = COVERAGE_QUALITY_PROMPT.format(
            requirement_json="{}", testcases_json="{}"
        )
        assert len(result) > 0

    def test_format_quality_prompt_has_placeholder(self):
        """Format quality prompt should have testcases placeholder."""
        assert "{testcases_json}" in FORMAT_QUALITY_PROMPT
        result = FORMAT_QUALITY_PROMPT.format(testcases_json="{}")
        assert len(result) > 0

    def test_testcase_generation_prompt_has_placeholders(self):
        """Test case generation prompt should have requirements and guidelines placeholders."""
        assert "{requirements_json}" in TESTCASE_GENERATION_PROMPT
        assert "{guidelines_text}" in TESTCASE_GENERATION_PROMPT
        result = TESTCASE_GENERATION_PROMPT.format(
            requirements_json="{}", guidelines_text="test guidelines"
        )
        assert "test guidelines" in result

    def test_format_fix_prompt_has_placeholders(self):
        """Format fix prompt should have testcase and issues placeholders."""
        assert "{testcase_json}" in FORMAT_FIX_PROMPT
        assert "{issues_json}" in FORMAT_FIX_PROMPT
        result = FORMAT_FIX_PROMPT.format(testcase_json="{}", issues_json="{}")
        assert len(result) > 0

    def test_all_prompts_request_json_output(self):
        """All prompts should request JSON output."""
        prompts = [
            FS_EXTRACTION_PROMPT,
            TESTCASE_EXTRACTION_PROMPT,
            MATCHING_PROMPT,
            COVERAGE_QUALITY_PROMPT,
            FORMAT_QUALITY_PROMPT,
            TESTCASE_GENERATION_PROMPT,
            FORMAT_FIX_PROMPT,
        ]
        for prompt in prompts:
            assert "json" in prompt.lower() or "JSON" in prompt
