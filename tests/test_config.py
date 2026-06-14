# tc_refresh/tests/test_config.py
"""Tests for config loading and validation."""
import tempfile
import os
import pytest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from config import Config, load_config


VALID_CONFIG_YAML = """
fs:
  paths:
    - "./specs/fs.xlsx"
  type: "auto"

test_cases:
  paths:
    - "./cases/tc.xlsx"
  type: "auto"

guidelines:
  path: "./guidelines/func_design_skill.md"

output:
  dir: "./output"
  cases_file: "refreshed_cases.xlsx"
  report_file: "coverage_report.md"

llm:
  backend: "ollama"
  base_url: "http://localhost:11434"
  model: "qwen2.5:14b"
  temperature: 0.3
  max_tokens: 4096

matching:
  similarity_threshold: 0.7
  chunk_size: 10

generation:
  max_cases_per_gap: 5
  design_methods:
    - "equivalence_partitioning"
    - "boundary_value"
    - "scenario"
    - "state_transition"

dry_run: false
"""


class TestConfig:
    def test_load_valid_config(self):
        """Should load and parse a valid config YAML file."""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(VALID_CONFIG_YAML)
            config_path = f.name

        try:
            config = load_config(config_path)
            assert config.fs.paths == ["./specs/fs.xlsx"]
            assert config.fs.type == "auto"
            assert config.test_cases.paths == ["./cases/tc.xlsx"]
            assert config.llm.backend == "ollama"
            assert config.llm.model == "qwen2.5:14b"
            assert config.matching.similarity_threshold == 0.7
            assert config.generation.max_cases_per_gap == 5
            assert config.dry_run is False
        finally:
            os.unlink(config_path)

    def test_load_config_defaults(self):
        """Should apply defaults for optional fields."""
        minimal_yaml = """
fs:
  paths:
    - "./specs/fs.xlsx"
test_cases:
  paths:
    - "./cases/tc.xlsx"
guidelines:
  path: "./guidelines/func_design_skill.md"
output:
  dir: "./output"
llm:
  backend: "ollama"
  model: "qwen2.5:14b"
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(minimal_yaml)
            config_path = f.name

        try:
            config = load_config(config_path)
            assert config.fs.type == "auto"
            assert config.llm.temperature == 0.3
            assert config.llm.max_tokens == 4096
            assert config.matching.similarity_threshold == 0.7
            assert config.matching.chunk_size == 10
            assert config.generation.max_cases_per_gap == 5
            assert config.dry_run is False
        finally:
            os.unlink(config_path)

    def test_invalid_llm_backend_raises(self):
        """Should raise ValueError for unsupported LLM backend."""
        bad_yaml = """
fs:
  paths:
    - "./specs/fs.xlsx"
test_cases:
  paths:
    - "./cases/tc.xlsx"
guidelines:
  path: "./guidelines/func_design_skill.md"
output:
  dir: "./output"
llm:
  backend: "openai"
  model: "gpt-4"
"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(bad_yaml)
            config_path = f.name

        try:
            with pytest.raises(ValueError, match="backend"):
                load_config(config_path)
        finally:
            os.unlink(config_path)

    def test_missing_required_field_raises(self):
        """Should raise ValueError when required field is missing."""
        bad_yaml = """
fs:
  paths:
    - "./specs/fs.xlsx"
test_cases:
  paths:
    - "./cases/tc.xlsx"
guidelines:
  path: "./guidelines/func_design_skill.md"
output:
  dir: "./output"
"""
        # llm section is missing
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            f.write(bad_yaml)
            config_path = f.name

        try:
            with pytest.raises(ValueError, match="llm"):
                load_config(config_path)
        finally:
            os.unlink(config_path)