"""Mutation harness for the DMA and watchdog guards in rtl/uart_ctrl.sv.

Each mutant runs in a temporary copy of the repo. The committed RTL is never edited. Each copy
removes one guard from rtl/uart_ctrl.sv, and only tests/test_dma_wdt_rtl.py runs against it.

The point is to show that the demo reports come from the RTL. If the guard is removed, the bug
snippet should stop reporting. The harness passes only when:
- the baseline copy has no failing test, and
- each mutant makes its expected replay test fail, and that failure is an empty report list
  (the report disappeared), not a different error.

Run from an environment where cocotb and make are on PATH, for example after activating ~/.venv:
    python tests/mutate_dma_wdt.py
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = "test_dma_wdt_rtl"
RTL_PATH = "rtl/uart_ctrl.sv"
EMPTY_REPORT_TEXT = "reports: []"

IGNORE = shutil.ignore_patterns(
    ".git", "web", "node_modules", "sim_build", "results.xml",
    ".hypothesis", ".pytest_cache", "__pycache__", "*.pyc",
)

# name: (text to replace in rtl/uart_ctrl.sv, replacement, replay test expected to fail)
GUARD_MUTANTS = {
    "G1_dma_addr_guard_removed": (
        "(~wdata[0] | (dma_addr != 8'd0))",
        "(~wdata[0] | 1'b1)",
        "test_replay_dma_missing_addr_reports_enable_bit",
    ),
    "G2_wdt_window_guard_removed": (
        "sel_wdt_feed & wdt_armed & wdata[0]",
        "sel_wdt_feed & wdata[0]",
        "test_replay_wdt_missing_key_reports_kick_bit",
    ),
}

RUNNING_RE = re.compile(rf"running {MODULE}\.(\w+)")
SUMMARY_RE = re.compile(rf"\*\* {MODULE}\.(\w+)\s+(PASS|FAIL)")
ASSERT_RE = re.compile(r"AssertionError: (.*)$")


def run_copy(name, old, new, workdir):
    """Copy the repo, apply one text change to the RTL copy (if any), and run this module only."""
    dst = workdir / name
    shutil.copytree(REPO, dst, ignore=IGNORE)
    if old is not None:
        target = dst / RTL_PATH
        text = target.read_bytes().decode("utf-8")
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{name}: expected one match in {RTL_PATH}, found {count}")
        target.write_bytes(text.replace(old, new).encode("utf-8"))
    result = subprocess.run(
        ["make", f"COCOTB_TEST_MODULES={MODULE}"],
        cwd=dst / "tests", capture_output=True, text=True,
    )
    return result.returncode, result.stdout + result.stderr


def parse(output):
    """Return {test name: (PASS|FAIL, [assertion messages])} from cocotb output."""
    results = {}
    current = None
    for line in output.splitlines():
        match = RUNNING_RE.search(line)
        if match:
            current = match.group(1)
            results.setdefault(current, ("", []))
            continue
        match = SUMMARY_RE.search(line)
        if match:
            name, status = match.group(1), match.group(2)
            _, messages = results.get(name, ("", []))
            results[name] = (status, messages)
            continue
        match = ASSERT_RE.search(line)
        if match and current is not None:
            status, messages = results.get(current, ("", []))
            messages.append(match.group(1).strip())
            results[current] = (status, messages)
    return results


def report(label, code, results, expected_test):
    """Print the outcome of one run. Return True when the run is as expected."""
    print(f"== {label} ==")
    print(f"make exit code: {code}")
    failed = [name for name, (status, _) in results.items() if status == "FAIL"]
    for name, (status, messages) in results.items():
        print(f"  {status} {name}")
        for message in messages:
            print(f"      AssertionError: {message[:160]}")
    if expected_test is None:
        ok = not failed
        print(f"  baseline failing tests: {failed or 'none'}")
        return ok
    messages = results.get(expected_test, ("", []))[1]
    caught = expected_test in failed
    empty = any(EMPTY_REPORT_TEXT in message for message in messages)
    print(f"  expected failing test {expected_test}: {'failed' if caught else 'NOT failed'}")
    print(f"  failure is an empty report list: {'yes' if empty else 'NO'}")
    return caught and empty


def main():
    workdir = Path(tempfile.mkdtemp(prefix="dma_wdt_mut_"))
    all_ok = True
    try:
        print("##### Baseline: unmodified copy #####")
        code, output = run_copy("baseline", None, None, workdir)
        all_ok &= report("baseline (unmodified RTL)", code, parse(output), None)

        print("\n##### Guard mutants (rtl/uart_ctrl.sv) #####")
        for name, (old, new, expected) in GUARD_MUTANTS.items():
            code, output = run_copy(name, old, new, workdir)
            all_ok &= report(f"{name}", code, parse(output), expected)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    print("\nALL CHECKS AS EXPECTED" if all_ok else "\nSOME CHECKS FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
