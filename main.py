"""Test Case Refresh Tool - CLI Entry Point.

Usage:
    python main.py --config config.yaml
    python main.py --config config.yaml --dry-run
"""

import argparse
import logging
import sys
from datetime import datetime
from pathlib import Path

from config import load_config
from pipeline import run_pipeline


def setup_logging(output_dir: str, verbose: bool = False):
    """Configure logging to console and file.

    Args:
        output_dir: Directory for log file
        verbose: Enable debug-level logging
    """
    log_dir = Path(output_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = log_dir / f"tc_refresh_{timestamp}.log"

    # Root logger
    logger = logging.getLogger()
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
    logger.addHandler(console)

    # File handler
    file_handler = logging.FileHandler(str(log_file), encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )
    logger.addHandler(file_handler)

    logger.info(f"Log file: {log_file}")


def main():
    parser = argparse.ArgumentParser(
        description="Test Case Refresh Tool - ensure FS coverage and format compliance"
    )
    parser.add_argument(
        "--config",
        "-c",
        required=True,
        help="Path to YAML config file",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run without writing output files (overrides config setting)",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable debug-level logging",
    )

    args = parser.parse_args()

    # Load config
    try:
        config = load_config(args.config)
    except (FileNotFoundError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)

    # Override dry-run from CLI
    if args.dry_run:
        config.dry_run = True

    # Setup logging
    setup_logging(config.output.dir, args.verbose)

    # Run pipeline
    try:
        state = run_pipeline(config)
    except KeyboardInterrupt:
        print("\nInterrupted by user.", file=sys.stderr)
        sys.exit(130)
    except Exception as e:
        logging.getLogger(__name__).error(f"Pipeline failed: {e}", exc_info=True)
        sys.exit(1)

    # Exit with error code if there were errors
    if state.errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
