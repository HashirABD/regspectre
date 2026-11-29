"""Mutation harness for the UART_ISR cocotb link tests in tests/test_rdl_isr_link.py.

Each mutant runs in a temporary copy of the repo. The committed RDL and RTL are never edited.
Each copy has one change, and only tests/test_rdl_isr_link.py runs against it.

Two categories are reported separately:
- Schema guard mutants change rtl/uart_ctrl.rdl. The test's access guard should reject them.
- RTL behavior mutants change rtl/uart_ctrl.sv. The bus read should disagree with the RDL model,
  and the failure should be a value mismatch, not the access guard.

Run from an environment where cocotb and make are on PATH, for example after activating ~/.venv:
    python tests/mutate_isr.py
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
MODULE = "test_rdl_isr_link"
GUARD_TEXT = "models only W1C and RO"

IGNORE = shutil.ignore_patterns(
    ".git", "web", "node_modules", "sim_build", "results.xml",
    ".hypothesis", ".pytest_cache", "__pycache__", "*.pyc",
)

# name: (file relative to the repo root, text to replace, replacement, test expected to fail)
SCHEMA_GUARD_MUTANTS = {
    "S1_bit0_tx_done_no_woclr": (
        "rtl/uart_ctrl.rdl",
        "            sw = rw;\n            onwrite = woclr;\n        } TX_DONE[0:0]",
        "            sw = rw;\n        } TX_DONE[0:0]",
        "test_isr_bit0_tx_done_w1c",
    ),
    "S2_bit1_rx_ready_r_to_rw": (
        "rtl/uart_ctrl.rdl",
        "            sw = r;\n        } RX_READY[1:1]",
        "            sw = rw;\n        } RX_READY[1:1]",
        "test_isr_bit1_rx_ready_ro",
    ),
    "S3_bit2_parity_err_no_woclr": (
        "rtl/uart_ctrl.rdl",
        "            sw = rw;\n            onwrite = woclr;\n        } PARITY_ERR[2:2]",
        "            sw = rw;\n        } PARITY_ERR[2:2]",
        "test_isr_bit2_parity_err_w1c",
    ),
}

RTL_BEHAVIOR_MUTANTS = {
    "A_bit0_not_w1c": (
        "rtl/uart_ctrl.sv",
        "(wdata[3:0] & 4'b1101)",
        "(wdata[3:0] & 4'b1100)",
        "test_isr_bit0_tx_done_w1c",
    ),
    "B_bit2_not_w1c": (
        "rtl/uart_ctrl.sv",
        "(wdata[3:0] & 4'b1101)",
        "(wdata[3:0] & 4'b1001)",
        "test_isr_bit2_parity_err_w1c",
    ),
    "C_bit1_clearable_by_write": (
        "rtl/uart_ctrl.sv",
        "(wdata[3:0] & 4'b1101)",
        "(wdata[3:0] & 4'b1111)",
        "test_isr_bit1_rx_ready_ro",
    ),
}

RUNNING_RE = re.compile(r"running test_rdl_isr_link\.(\w+)")
SUMMARY_RE = re.compile(r"\*\* test_rdl_isr_link\.(\w+)\s+(PASS|FAIL)")
ASSERT_RE = re.compile(r"AssertionError: (.*)$")


def run_copy(name, rel_path, old, new, workdir):
    """Copy the repo, apply one text change to rel_path in the copy, and run this module only."""
    dst = workdir / name
    shutil.copytree(REPO, dst, ignore=IGNORE)
    if old is not None:
        target = dst / rel_path
        text = target.read_bytes().decode("utf-8")
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{name}: expected one match in {rel_path}, found {count}")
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
    """Print the outcome for one run. Return True when the expected test failed."""
    print(f"== {label} ==")
    print(f"make exit code: {code}")
    failed = [name for name, (status, _) in results.items() if status == "FAIL"]
    for name, (status, messages) in results.items():
        print(f"  {status} {name}")
        for message in messages:
            kind = "access guard" if GUARD_TEXT in message else "value mismatch"
            print(f"      [{kind}] AssertionError: {message}")
    if expected_test is None:
        return not failed
    caught = expected_test in failed
    print(f"  expected failing test {expected_test}: {'failed' if caught else 'NOT failed'}")
    return caught


def main():
    all_ok = True
    workdir = Path(tempfile.mkdtemp(prefix="isr_mut_"))
    try:
        print("##### Baseline: unmodified copy #####")
        code, output = run_copy("baseline", None, None, None, workdir)
        results = parse(output)
        all_ok &= report("baseline (unmodified RDL and RTL)", code, results, None)

        print("\n##### Schema guard mutants (rtl/uart_ctrl.rdl) #####")
        for name, (rel_path, old, new, expected) in SCHEMA_GUARD_MUTANTS.items():
            code, output = run_copy(name, rel_path, old, new, workdir)
            all_ok &= report(f"{name} ({rel_path})", code, parse(output), expected)

        print("\n##### RTL behavior mutants (rtl/uart_ctrl.sv), RDL unmodified #####")
        for name, (rel_path, old, new, expected) in RTL_BEHAVIOR_MUTANTS.items():
            code, output = run_copy(name, rel_path, old, new, workdir)
            all_ok &= report(f"{name} ({rel_path})", code, parse(output), expected)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)

    print("\nALL CHECKS AS EXPECTED" if all_ok else "\nSOME CHECKS FAILED")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
