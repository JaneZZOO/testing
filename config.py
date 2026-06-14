# tc_refresh/config.py
"""Config loading and validation from YAML file."""

from dataclasses import dataclass, field
from pathlib import Path
import yaml


@dataclass
class FSConfig:
    paths: list[str] = field(default_factory=list)
    type: str = "auto"


@dataclass
class TestCasesConfig:
    paths: list[str] = field(default_factory=list)
    type: str = "auto"


@dataclass
class GuidelinesConfig:
    path: str = ""


@dataclass
class OutputConfig:
    dir: str = "./output"
    cases_file: str = "refreshed_cases.xlsx"
    report_file: str = "coverage_report.md"


@dataclass
class LLMConfig:
    backend: str = "ollama"
    base_url: str = "http://localhost:11434"
    model: str = "qwen2.5:14b"
    temperature: float = 0.3
    max_tokens: int = 4096


@dataclass
class MatchingConfig:
    similarity_threshold: float = 0.7
    chunk_size: int = 10


@dataclass
class GenerationConfig:
    max_cases_per_gap: int = 5
    design_methods: list[str] = field(default_factory=lambda: [
        "equivalence_partitioning",
        "boundary_value",
        "scenario",
        "state_transition",
    ])


@dataclass
class Config:
    fs: FSConfig
    test_cases: TestCasesConfig
    guidelines: GuidelinesConfig
    output: OutputConfig
    llm: LLMConfig
    matching: MatchingConfig
    generation: GenerationConfig
    dry_run: bool = False


VALID_BACKENDS = {"ollama", "lmstudio"}


def load_config(path: str) -> Config:
    """Load and validate config from a YAML file.

    Args:
        path: Path to the YAML config file.

    Returns:
        A validated Config object.

    Raises:
        FileNotFoundError: If the config file does not exist.
        ValueError: If the config is invalid.
    """
    config_path = Path(path)
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {path}")

    with open(config_path, "r", encoding="utf-8") as f:
        raw = yaml.safe_load(f)

    if raw is None:
        raise ValueError(f"Config file is empty: {path}")

    # Validate required top-level sections
    for section in ["fs", "test_cases", "guidelines", "output", "llm"]:
        if section not in raw:
            raise ValueError(f"Missing required config section: '{section}'")

    # Parse LLM config
    llm_raw = raw["llm"]
    if "backend" not in llm_raw:
        raise ValueError("llm.backend is required")
    if llm_raw["backend"] not in VALID_BACKENDS:
        raise ValueError(
            f"Unsupported LLM backend: '{llm_raw['backend']}'. "
            f"Must be one of: {', '.join(VALID_BACKENDS)}"
        )
    if "model" not in llm_raw:
        raise ValueError("llm.model is required")

    llm = LLMConfig(
        backend=llm_raw["backend"],
        base_url=llm_raw.get("base_url", "http://localhost:11434"),
        model=llm_raw["model"],
        temperature=llm_raw.get("temperature", 0.3),
        max_tokens=llm_raw.get("max_tokens", 4096),
    )

    # Parse FS config
    fs_raw = raw["fs"]
    fs = FSConfig(
        paths=fs_raw.get("paths", []),
        type=fs_raw.get("type", "auto"),
    )

    # Parse test cases config
    tc_raw = raw["test_cases"]
    test_cases = TestCasesConfig(
        paths=tc_raw.get("paths", []),
        type=tc_raw.get("type", "auto"),
    )

    # Parse guidelines config
    gl_raw = raw["guidelines"]
    guidelines = GuidelinesConfig(
        path=gl_raw.get("path", ""),
    )

    # Parse output config
    out_raw = raw["output"]
    output = OutputConfig(
        dir=out_raw.get("dir", "./output"),
        cases_file=out_raw.get("cases_file", "refreshed_cases.xlsx"),
        report_file=out_raw.get("report_file", "coverage_report.md"),
    )

    # Parse matching config
    match_raw = raw.get("matching", {})
    matching = MatchingConfig(
        similarity_threshold=match_raw.get("similarity_threshold", 0.7),
        chunk_size=match_raw.get("chunk_size", 10),
    )

    # Parse generation config
    gen_raw = raw.get("generation", {})
    generation = GenerationConfig(
        max_cases_per_gap=gen_raw.get("max_cases_per_gap", 5),
        design_methods=gen_raw.get("design_methods", [
            "equivalence_partitioning",
            "boundary_value",
            "scenario",
            "state_transition",
        ]),
    )

    return Config(
        fs=fs,
        test_cases=test_cases,
        guidelines=guidelines,
        output=output,
        llm=llm,
        matching=matching,
        generation=generation,
        dry_run=raw.get("dry_run", False),
    )