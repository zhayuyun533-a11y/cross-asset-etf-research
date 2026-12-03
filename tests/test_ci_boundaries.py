"""Python CI must not depend on an accidentally available R installation."""

import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
R_TEST_FILES = (
    "tests/test_r_entry.py",
    "tests/test_exposure_entry.py",
    "tests/test_stata_factors.py",
    "tests/test_r_input_scope.py",
    "tests/test_proxy_coverage.py",
    "tests/test_public_report.py",
)


def selected_tests(expression):
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", expression, *R_TEST_FILES],
        cwd=ROOT,
        env={**os.environ, "ETF_RSCRIPT": "/unconfigured/Rscript"},
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return [line for line in result.stdout.splitlines() if line.startswith("tests/") and "::" in line]


def test_python_selection_excludes_all_r_dependent_cases():
    nodes = selected_tests("not native_r")
    assert not any("test_report_receipt_rejects_inputs_changed_after_loading" in node for node in nodes)
    assert [node for node in nodes if not node.startswith("tests/test_public_report.py::")] == [
        "tests/test_stata_factors.py::test_factor_boundary_module_is_available"
    ]


def test_native_r_selection_retains_each_r_dependent_module():
    nodes = selected_tests("native_r")
    assert all(any(node.startswith(name + "::") for node in nodes) for name in R_TEST_FILES)
    assert not any("test_factor_boundary_module_is_available" in node for node in nodes)
