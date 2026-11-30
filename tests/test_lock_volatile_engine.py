"""Pure pytest checks for the lock sequence and volatile classes: parser, intended model, detector.
This module does not import cocotb and needs no simulator. The RTL and replay checks are in
tests/test_lock_volatile_rtl.py.
"""

import pytest

from engine.c_parser import ParseError, parse, parse_user_snippet
from engine.detector import Violation_Report, detect_lock_violations, detect_stale_reads
from engine.intended_model import lock_window_before, reused_reads
from engine.regmap import CTRL_ADDR, LOCK_ADDR, PROTECTED_REGISTERS, UNLOCK_KEY
from engine.snippets import DEMO_SOURCES

SOURCES = dict(DEMO_SOURCES)


def _ops(name):
    return parse(SOURCES[name])


def test_regmap_has_lock_and_ctrl_with_the_rtl_addresses():
    assert LOCK_ADDR == 0x4000100C
    assert CTRL_ADDR == 0x40001010
    assert UNLOCK_KEY == 0xA5
    assert PROTECTED_REGISTERS == {"UART_CTRL": "UART_LOCK"}


@pytest.mark.parametrize("name", [name for name, _ in DEMO_SOURCES])
def test_every_demo_source_is_accepted_by_the_user_snippet_parser(name):
    assert parse_user_snippet(SOURCES[name])


def test_stale_read_snippet_is_a_non_volatile_alias_read_twice():
    ops = _ops("VOLATILE_STALE_READ_SNIPPET")
    assert [(op.kind, op.reg, op.via, op.volatile) for op in ops] == [
        ("READ", "UART_ISR", "isr", False),
        ("READ", "UART_ISR", "isr", False),
    ]
    assert reused_reads(ops) == {1}


def test_volatile_alias_snippet_has_no_reused_reads():
    ops = _ops("VOLATILE_READ_SNIPPET")
    assert all(op.volatile for op in ops)
    assert reused_reads(ops) == set()


def test_reuse_is_dropped_by_a_write_to_the_register_and_by_a_new_handler():
    src = (
        "void h(void) {\n"
        "    uint32_t *isr = (uint32_t *)0x40001004;\n"
        "    uint32_t a = *isr;\n"
        "    UART_ISR = (1U << TX_DONE);\n"
        "    uint32_t b = *isr;\n"
        "}\n"
        "void g(void) {\n"
        "    uint32_t *isr = (uint32_t *)0x40001004;\n"
        "    uint32_t c = *isr;\n"
        "}\n"
    )
    ops = parse(src)
    assert reused_reads(ops) == set()


def test_lock_window_opens_on_the_key_and_closes_on_the_next_write():
    ops = parse(
        "void h(void) {\n"
        "    UART_LOCK = 0xA5U;\n"
        "    UART_ISR = (1U << TX_DONE);\n"
        "    UART_CTRL = (1U << ENABLE);\n"
        "}\n"
    )
    assert [lock_window_before(ops, i) for i in range(len(ops))] == [False, True, False]


def test_missing_unlock_write_is_reported_on_enable_with_intended_1_actual_0():
    ops = _ops("LOCK_MISSING_UNLOCK_SNIPPET")
    assert lock_window_before(ops, 0) is False
    reports = detect_lock_violations(ops[0], pre=0, actual=0, cycle=3, window_open=False)
    assert reports == [Violation_Report("UART_CTRL", 0, 1, 0, 3, 2)]


def test_unlocked_write_is_not_reported_by_the_lock_check():
    ops = _ops("LOCK_UNLOCK_SNIPPET")
    assert lock_window_before(ops, 1) is True
    assert detect_lock_violations(ops[1], pre=0, actual=1, cycle=3, window_open=True) == []


def test_lock_check_ignores_registers_other_than_ctrl():
    ops = _ops("ISR_DIRECT_SNIPPET")
    assert detect_lock_violations(ops[0], pre=0, actual=0, cycle=3, window_open=False) == []


def test_stale_read_reports_each_bit_that_changed_with_intended_fresh_and_actual_cached():
    ops = _ops("VOLATILE_STALE_READ_SNIPPET")
    reports = detect_stale_reads([(ops[1], 0b0000, 0b0100, 5)])
    assert reports == [Violation_Report("UART_ISR", 2, 1, 0, 5, 4)]


def test_stale_read_with_no_change_reports_nothing():
    ops = _ops("VOLATILE_STALE_READ_SNIPPET")
    assert detect_stale_reads([(ops[1], 0b0100, 0b0100, 5)]) == []


def test_stale_read_reports_a_bit_that_cleared_with_intended_0():
    ops = _ops("VOLATILE_STALE_READ_SNIPPET")
    reports = detect_stale_reads([(ops[1], 0b0100, 0b0000, 5)])
    assert reports == [Violation_Report("UART_ISR", 2, 0, 1, 5, 4)]


def test_stale_read_rejects_a_value_outside_the_register_width():
    ops = _ops("VOLATILE_STALE_READ_SNIPPET")
    with pytest.raises(ValueError):
        detect_stale_reads([(ops[1], 0x10, 0, 5)])


REJECTED = [
    pytest.param("void h(void) {\n    *p = 1;\n}\n", 2, "pointer arithmetic and dereference", id="undeclared-alias"),
    pytest.param("void h(void) {\n    uint32_t *p = UART_ISR;\n}\n", 2, "expected '('", id="pointer-without-cast"),
    pytest.param("void h(void) {\n    uint32_t *p = (uint32_t *)0x40001000;\n}\n", 2, "is not a register", id="address-not-a-register"),
    pytest.param("void h(void) {\n    uint8_t *p = (uint8_t *)0x40001008;\n}\n", 2, "read-to-clear", id="alias-to-rdr"),
    pytest.param("void h(void) {\n    UART_LOCK = 0x12U;\n}\n", 2, "accepts only the unlock key", id="lock-wrong-key"),
    pytest.param("void h(void) {\n    UART_LOCK |= 0xA5U;\n}\n", 2, "plain assignment", id="lock-rmw"),
    pytest.param("void h(void) {\n    UART_CTRL |= (1U << ENABLE);\n}\n", 2, "accepts only", id="ctrl-rmw"),
    pytest.param("void h(void) {\n    UART_ISR = (1U << TX_DONE);\n    UART_CTRL = (1U << ENABLE);\n}\n", 3, "only UART_ISR", id="isr-with-ctrl"),
    pytest.param("void h(void) {\n    UART_ISR = (1U << TX_DONE);\n    UART_LOCK = 0xA5U;\n}\n", 3, "only UART_ISR", id="isr-with-lock"),
    pytest.param("void h(void) {\n    uint32_t *p = (uint32_t *)0x40001004;\n    *p = (1U << ENABLE);\n}\n", 3, "unknown bit 'ENABLE' for UART_ISR", id="enable-on-isr-alias"),
    pytest.param("void h(void) {\n    uint32_t *p = (uint32_t *)0x4000100C;\n    *p = 0xA5U;\n}\n", 3, "does not match an accepted form", id="alias-write-to-lock"),
    pytest.param("void h(void) {\n    volatile uint32_t x = UART_ISR;\n}\n", 2, "volatile is supported only", id="volatile-non-pointer"),
    pytest.param("void h(void) {\n    int *p = (int *)0x40001004;\n}\n", 2, "keyword 'int' is not supported", id="unsupported-pointer-type"),
    pytest.param("void h(void) {\n    uint32_t *p = (uint32_t *)0x40001004;\n    uint32_t *p = (uint32_t *)0x40001004;\n}\n", 3, "already in use", id="redeclared-alias"),
]


@pytest.mark.parametrize("source, line, fragment", REJECTED)
def test_unsafe_or_unsupported_forms_are_rejected_on_their_line(source, line, fragment):
    with pytest.raises(ParseError) as info:
        parse_user_snippet(source)
    assert info.value.line == line
    assert fragment in info.value.message
