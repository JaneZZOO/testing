"""Tests for Excel writer."""
import sys
import tempfile
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from output.excel_writer import ExcelWriter


def test_write_excel_creates_file():
    """Should create an Excel file when writing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = os.path.join(tmpdir, "test.xlsx")
        writer = ExcelWriter(output_path)

        # Write empty data
        writer.write([], [], [])

        assert os.path.exists(output_path)
