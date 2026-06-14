"""Semantic Matcher - Match test cases to FS requirements using LLM.

Uses LLM to determine which test cases cover which requirements,
with configurable confidence threshold and chunking for large inputs.
"""
import json
import logging
from typing import Any

from llm.client import LLMClient
from llm.prompts import SYSTEM_QA_ANALYST, MATCHING_PROMPT
from models import FSRequirement, TestCase

logger = logging.getLogger(__name__)


class SemanticMatcher:
    """LLM-based semantic matcher for FS requirements and test cases."""

    def __init__(
        self,
        llm_client: LLMClient,
        similarity_threshold: float = 0.7,
        chunk_size: int = 10,
    ):
        """Initialize semantic matcher.

        Args:
            llm_client: LLM client for matching
            similarity_threshold: Minimum confidence score (0.0-1.0) to keep a match
            chunk_size: Number of requirements per LLM call
        """
        self.llm_client = llm_client
        self.similarity_threshold = similarity_threshold
        self.chunk_size = chunk_size

    def match(
        self,
        requirements: list[FSRequirement],
        test_cases: list[TestCase],
    ) -> list[dict[str, Any]]:
        """Match test cases to requirements using semantic similarity.

        Populates the matched_fs_ids field on each TestCase.

        Args:
            requirements: List of FS requirements
            test_cases: List of test cases

        Returns:
            List of match dictionaries with requirement_id, test_case_id, confidence
        """
        if not requirements or not test_cases:
            logger.warning("No requirements or test cases to match")
            return []

        logger.info(
            f"Matching {len(requirements)} requirements to {len(test_cases)} test cases "
            f"(threshold: {self.similarity_threshold})"
        )

        # Chunk requirements to manage prompt size
        chunks = self._chunk_requirements(requirements)
        logger.info(f"Split into {len(chunks)} chunks of ~{self.chunk_size} requirements")

        all_matches = []

        for chunk_idx, chunk in enumerate(chunks, 1):
            logger.info(f"Processing chunk {chunk_idx}/{len(chunks)}...")
            chunk_matches = self._match_chunk(chunk, test_cases)
            all_matches.extend(chunk_matches)

        # Filter by threshold
        filtered_matches = [
            m for m in all_matches if m["confidence"] >= self.similarity_threshold
        ]

        logger.info(
            f"Found {len(filtered_matches)} matches "
            f"(filtered from {len(all_matches)} total)"
        )

        # Populate matched_fs_ids on test cases
        self._populate_matches(test_cases, filtered_matches)

        return filtered_matches

    def _chunk_requirements(
        self, requirements: list[FSRequirement]
    ) -> list[list[FSRequirement]]:
        """Split requirements into chunks.

        Args:
            requirements: Full list of requirements

        Returns:
            List of requirement chunks
        """
        chunks = []
        for i in range(0, len(requirements), self.chunk_size):
            chunks.append(requirements[i : i + self.chunk_size])
        return chunks

    def _match_chunk(
        self,
        requirements: list[FSRequirement],
        test_cases: list[TestCase],
    ) -> list[dict[str, Any]]:
        """Match a chunk of requirements to test cases.

        Args:
            requirements: Chunk of requirements to match
            test_cases: All test cases

        Returns:
            List of match dictionaries
        """
        requirements_json = json.dumps(
            [
                {
                    "id": req.id,
                    "title": req.title,
                    "description": req.description,
                    "keywords": req.keywords,
                }
                for req in requirements
            ],
            indent=2,
        )

        testcases_json = json.dumps(
            [
                {
                    "id": tc.id,
                    "title": tc.title,
                    "steps": tc.steps,
                    "expected_result": tc.expected_result,
                    "test_type": tc.case_type,
                }
                for tc in test_cases
            ],
            indent=2,
        )

        try:
            prompt = MATCHING_PROMPT.format(
                requirements_json=requirements_json,
                testcases_json=testcases_json,
                min_confidence=self.similarity_threshold,
            )

            response = self.llm_client.chat_json(SYSTEM_QA_ANALYST, prompt)

            matches = response.get("matches", [])

            # Add source chunk info
            for match in matches:
                match["chunk_requirements"] = [r.id for r in requirements]

            return matches

        except Exception as e:
            logger.error(f"Chunk matching failed: {e}")
            return []

    def _populate_matches(
        self,
        test_cases: list[TestCase],
        matches: list[dict[str, Any]],
    ) -> None:
        """Populate matched_fs_ids on test cases based on matches.

        Args:
            test_cases: List of test cases to update
            matches: List of match dictionaries
        """
        # Build lookup: test_case_id -> list of requirement_ids
        tc_to_reqs: dict[str, list[str]] = {}
        for match in matches:
            tc_id = match.get("test_case_id", "")
            req_id = match.get("requirement_id", "")
            if tc_id and req_id:
                if tc_id not in tc_to_reqs:
                    tc_to_reqs[tc_id] = []
                tc_to_reqs[tc_id].append(req_id)

        # Update test cases
        for tc in test_cases:
            if tc.id in tc_to_reqs:
                tc.matched_fs_ids = tc_to_reqs[tc.id]

        matched_count = sum(1 for tc in test_cases if tc.matched_fs_ids)
        logger.info(f"Matched {matched_count}/{len(test_cases)} test cases")


def match_requirements(
    requirements: list[FSRequirement],
    test_cases: list[TestCase],
    llm_client: LLMClient,
    similarity_threshold: float = 0.7,
    chunk_size: int = 10,
) -> list[dict[str, Any]]:
    """Convenience function to match requirements to test cases.

    Args:
        requirements: List of FS requirements
        test_cases: List of test cases
        llm_client: LLM client
        similarity_threshold: Minimum confidence score
        chunk_size: Requirements per LLM call

    Returns:
        List of match dictionaries
    """
    matcher = SemanticMatcher(llm_client, similarity_threshold, chunk_size)
    return matcher.match(requirements, test_cases)
