"""Pure pytest checks for write-only (WO) and reserved (RSVD) bit misuse: parser, intended model,
and detector. This module does not import cocotb and needs no simulator. The RTL and replay
checks are in tests/test_wo_rsvd_rtl.py.
"""

import pytest

from engine.c_parser import (
    KIND_READ, KIND_RMW, KIND_WRITE, Operation, ParseError, parse, parse_user_snippet,
)
from engine.detector import Violation_Report, detect_rsvd_writes, detect_wo_reads
from engine.intended_model import intended_state, written_value
from engine.regmap import CMD_ADDR, REGISTERS
from engine.snippets import DEMO_SOURCES

SOURCES = dict(DEMO_SOURCES)


def _ops(name):
    return parse(SOURCES[name])


def test_uart_cmd_schema_has_one_wo_bit_and_seven_rsvd_bits():
    assert CMD_ADDR == 0x40001014
    cmd = REGISTERS["UART_CMD"]
    assert cmd["width"] == 8
    assert cmd["bits"][0] == ("FLUSH", "WO")
    assert all(cmd["bits"][i] == (f"reserved[{i}]", "RSVD") for i in range(1, 8))


@pytest.mark.parametrize("name", [name for name, _ in DEMO_SOURCES])
def test_every_demo_source_is_accepted_by_the_user_snippet_parser(name):
    assert parse_user_snippet(SOURCES[name])


def test_read_back_snippet_is_a_write_then_a_read_of_uart_cmd():
    ops = _ops("WO_READ_BACK_SNIPPET")
    assert [(op.kind, op.reg, op.mask) for op in ops] == [
        (KIND_WRITE, "UART_CMD", 1),
        (KIND_READ, "UART_CMD", 0),
    ]


def test_wo_bit_read_back_is_reported_when_the_read_is_not_what_was_written():
    ops = _ops("WO_READ_BACK_SNIPPET")
    believed = intended_state(ops[0], 0)
    assert believed == 1
    reports = detect_wo_reads(ops[1], believed, 0, 3)
    assert reports == [Violation_Report("UART_CMD", 0, 1, 0, 3, 3)]


def test_wo_read_that_matches_the_written_value_is_clean():
    ops = _ops("WO_READ_BACK_SNIPPET")
    assert detect_wo_reads(ops[1], 1, 1, 3) == []


def test_wo_read_when_firmware_never_wrote_is_clean():
    ops = _ops("WO_READ_BACK_SNIPPET")
    assert detect_wo_reads(ops[1], 0, 0, 3) == []


def test_wo_check_ignores_writes_and_registers_without_wo_bits():
    write_ops = _ops("WO_WRITE_ONLY_SNIPPET")
    assert detect_wo_reads(write_ops[0], 1, 0, 2) == []
    isr = parse("void h(void) {\n    uint32_t s = UART_ISR;\n}\n")
    assert detect_wo_reads(isr[0], 1, 0, 2) == []


def test_rsvd_write_one_that_reads_back_as_one_is_reported():
    ops = _ops("RSVD_WRITE_ONE_SNIPPET")
    written = written_value(ops[0], 0)
    assert written == 0b1000
    reports = detect_rsvd_writes(ops[0], written, 0b1000, 2)
    assert reports == [Violation_Report("UART_CMD", 3, 0, 1, 2, 2)]


def test_rsvd_write_one_that_the_rtl_masks_is_not_reported():
    ops = _ops("RSVD_WRITE_ONE_SNIPPET")
    assert detect_rsvd_writes(ops[0], 0b1000, 0, 2) == []


def test_rsvd_write_zero_is_clean():
    ops = _ops("RSVD_WRITE_ZERO_SNIPPET")
    assert detect_rsvd_writes(ops[0], written_value(ops[0], 0), 0, 2) == []


def test_flush_write_is_clean_because_bit_zero_is_not_reserved():
    ops = _ops("WO_WRITE_ONLY_SNIPPET")
    assert detect_rsvd_writes(ops[0], written_value(ops[0], 0), 1, 2) == []


def test_rsvd_check_ignores_reads():
    ops = _ops("WO_READ_BACK_SNIPPET")
    assert detect_rsvd_writes(ops[1], 0xFF, 0xFF, 3) == []


def test_intended_state_of_a_wo_bit_is_the_written_bit():
    ops = _ops("WO_WRITE_ONLY_SNIPPET")
    assert intended_state(ops[0], 0) == 1


def test_intended_state_of_an_rsvd_bit_is_zero():
    ops = _ops("RSVD_WRITE_ONE_SNIPPET")
    assert intended_state(ops[0], 0) == 0


def test_written_value_of_a_set_rmw_keeps_pre_bits():
    op = Operation(KIND_RMW, "UART_CMD", 0b0001, "SET", 2, "h")
    assert written_value(op, 0b1000_0000) == 0b1000_0001


def test_written_value_of_a_clear_rmw_removes_masked_bits():
    op = Operation(KIND_RMW, "UART_CMD", 0b0001, "CLR", 2, "h")
    assert written_value(op, 0b1000_0001) == 0b1000_0000


REJECTED = [
    pytest.param("void h(void) {\n    UART_CMD = (1U << 9);\n}\n", 2, "outside UART_CMD bits 0..7", id="index-beyond-width"),
    pytest.param("void h(void) {\n    UART_CMD |= (1U << FLUSH);\n}\n", 2, "accepts only", id="cmd-rmw-form"),
    pytest.param("void h(void) {\n    UART_CMD = (1U << TX_DONE);\n}\n", 2, "unknown bit 'TX_DONE'", id="cmd-unknown-bit"),
    pytest.param("void h(void) {\n    UART_CMD = (1U << FLUSH);\n    UART_ISR = (1U << TX_DONE);\n}\n", 3, "only UART_ISR", id="cmd-with-isr"),
]


@pytest.mark.parametrize("source, line, fragment", REJECTED)
def test_unsupported_uart_cmd_forms_are_rejected_on_their_line(source, line, fragment):
    with pytest.raises(ParseError) as info:
        parse_user_snippet(source)
    assert info.value.line == line
    assert fragment in info.value.message


def test_read_declaration_of_uart_cmd_is_accepted_as_a_read():
    ops = parse("void h(void) {\n    uint8_t v = UART_CMD;\n}\n")
    assert [(op.kind, op.reg) for op in ops] == [(KIND_READ, "UART_CMD")]


@pytest.mark.parametrize("call", [
    lambda: detect_wo_reads(_ops("WO_READ_BACK_SNIPPET")[1], 0x100, 0, 3),
    lambda: detect_rsvd_writes(_ops("RSVD_WRITE_ONE_SNIPPET")[0], 0, 0x100, 2),
])
def test_values_outside_the_register_width_are_rejected(call):
    with pytest.raises(ValueError):
        call()
