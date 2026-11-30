"""Pure pytest checks for the DMA and watchdog register checks: schema, parser, feed window and detectors.

This module does not import cocotb and needs no simulator. The RTL and replay checks are in
tests/test_dma_wdt_rtl.py.
"""

import pytest

from engine.c_parser import KIND_READ, KIND_RMW, KIND_WRITE, MODE_SET, Operation, ParseError, parse, parse_user_snippet
from engine.detector import Violation_Report, detect_dma_violations, detect_wdt_violations
from engine.intended_model import intended_state, wdt_window_before
from engine.regmap import DMA_ADDR_ADDR, DMA_CTRL_ADDR, REGISTERS, WDT_FEED_ADDR, WDT_KEY_ADDR
from engine.snippets import DEMO_SOURCES

SOURCES = dict(DEMO_SOURCES)


def _ops(name):
    return parse(SOURCES[name])


def _summary(ops):
    return [(op.kind, op.reg, op.mask, op.c_line) for op in ops]


def test_schema_addresses_widths_and_access_types():
    assert DMA_ADDR_ADDR == 0x40001018
    assert DMA_CTRL_ADDR == 0x4000101C
    assert WDT_KEY_ADDR == 0x40001020
    assert WDT_FEED_ADDR == 0x40001024
    assert REGISTERS["DMA_ADDR"]["width"] == 8
    assert all(access == "RW" for _, access in REGISTERS["DMA_ADDR"]["bits"].values())
    assert REGISTERS["DMA_CTRL"]["width"] == 1
    assert REGISTERS["DMA_CTRL"]["bits"][0] == ("ENABLE", "RW")
    assert REGISTERS["WDT_KEY"]["width"] == 8
    assert all(access == "WO" for _, access in REGISTERS["WDT_KEY"]["bits"].values())
    assert REGISTERS["WDT_FEED"]["width"] == 1
    assert REGISTERS["WDT_FEED"]["bits"][0] == ("KICK", "RW")


def test_demo_snippets_parse_to_the_expected_operations():
    assert _summary(_ops("DMA_MISSING_ADDR_SNIPPET")) == [(KIND_WRITE, "DMA_CTRL", 1, 2)]
    assert _summary(_ops("DMA_VALID_ENABLE_SNIPPET")) == [
        (KIND_WRITE, "DMA_ADDR", 0x80, 2),
        (KIND_WRITE, "DMA_CTRL", 1, 3),
    ]
    assert _summary(_ops("WDT_MISSING_KEY_SNIPPET")) == [(KIND_WRITE, "WDT_FEED", 1, 2)]
    assert _summary(_ops("WDT_VALID_FEED_SNIPPET")) == [
        (KIND_WRITE, "WDT_KEY", 0x5A, 2),
        (KIND_WRITE, "WDT_FEED", 1, 3),
    ]


@pytest.mark.parametrize(
    "source, expected",
    [
        ("void h(void) {\n    DMA_ADDR = 0U;\n}\n", (KIND_WRITE, "DMA_ADDR", 0)),
        ("void h(void) {\n    DMA_ADDR = 255;\n}\n", (KIND_WRITE, "DMA_ADDR", 255)),
        ("void h(void) {\n    DMA_ADDR = 0xFFU;\n}\n", (KIND_WRITE, "DMA_ADDR", 255)),
        ("void h(void) {\n    DMA_CTRL = 0U;\n}\n", (KIND_WRITE, "DMA_CTRL", 0)),
        ("void h(void) {\n    WDT_KEY = 0x5AU;\n}\n", (KIND_WRITE, "WDT_KEY", 0x5A)),
        ("void h(void) {\n    WDT_KEY = 0x5a;\n}\n", (KIND_WRITE, "WDT_KEY", 0x5A)),
        ("void h(void) {\n    WDT_KEY = 0x5BU;\n}\n", (KIND_WRITE, "WDT_KEY", 0x5B)),
        ("void h(void) {\n    WDT_KEY = 0x00U;\n}\n", (KIND_WRITE, "WDT_KEY", 0x00)),
        ("void h(void) {\n    WDT_KEY = 255;\n}\n", (KIND_WRITE, "WDT_KEY", 0xFF)),
    ],
    ids=[
        "addr-zero", "addr-decimal-max", "addr-hex-max", "ctrl-clear", "key-upper", "key-lower",
        "key-wrong-value", "key-zero", "key-decimal-max",
    ],
)
def test_accepted_dma_and_watchdog_forms(source, expected):
    ops = parse_user_snippet(source)
    kind, reg, mask = expected
    assert [(op.kind, op.reg, op.mask) for op in ops] == [(kind, reg, mask)]


@pytest.mark.parametrize(
    "source, line, fragment",
    [
        pytest.param("void h(void) {\n    DMA_ADDR = 256;\n}\n", 2, "DMA_ADDR is 8 bits", id="addr-256"),
        pytest.param("void h(void) {\n    DMA_ADDR |= 1U;\n}\n", 2, "takes only a plain assignment", id="addr-or"),
        pytest.param("void h(void) {\n    DMA_CTRL = 2U;\n}\n", 2, "outside 0..1", id="ctrl-value-2"),
        pytest.param("void h(void) {\n    DMA_CTRL = (1U << 1);\n}\n", 2, "outside 0..1", id="ctrl-index-1"),
        pytest.param("void h(void) {\n    DMA_CTRL |= (1U << ENABLE);\n}\n", 2, "takes only a plain assignment", id="ctrl-or"),
        pytest.param("void h(void) {\n    uint32_t v = DMA_CTRL;\n}\n", 2, "not supported", id="ctrl-read"),
        pytest.param("void h(void) {\n    WDT_KEY = 0x100U;\n}\n", 2, "WDT_KEY is 8 bits", id="key-over-255"),
        pytest.param("void h(void) {\n    WDT_KEY |= 0x5AU;\n}\n", 2, "takes only a plain assignment", id="key-or"),
        pytest.param("void h(void) {\n    WDT_FEED = 0U;\n}\n", 2, "WDT_FEED accepts only", id="feed-clear"),
        pytest.param("void h(void) {\n    WDT_FEED = (1U << ENABLE);\n}\n", 2, "unknown bit 'ENABLE'", id="feed-wrong-bit"),
        pytest.param("void h(void) {\n    WDT_FEED &= ~(1U << KICK);\n}\n", 2, "takes only a plain assignment", id="feed-and"),
        pytest.param(
            "void h(void) {\n    DMA_CTRL = (1U << ENABLE);\n    WDT_FEED = (1U << KICK);\n}\n",
            3,
            "only DMA_ADDR",
            id="dma-with-wdt",
        ),
    ],
)
def test_rejected_dma_and_watchdog_forms_name_their_line(source, line, fragment):
    with pytest.raises(ParseError) as info:
        parse_user_snippet(source)
    assert info.value.line == line
    assert fragment in info.value.message


@pytest.mark.parametrize(
    "ops, index, expected",
    [
        ([], 0, False),
        ([Operation(KIND_WRITE, "WDT_KEY", 0x5A, "", 2, "h")], 1, True),
        ([Operation(KIND_WRITE, "WDT_KEY", 0x5B, "", 2, "h")], 1, False),
        (
            [
                Operation(KIND_WRITE, "WDT_KEY", 0x5A, "", 2, "h"),
                Operation(KIND_READ, "UART_ISR", 0, "", 3, "h"),
            ],
            2,
            True,
        ),
        (
            [
                Operation(KIND_WRITE, "WDT_KEY", 0x5A, "", 2, "h"),
                Operation(KIND_WRITE, "UART_ISR", 1, "", 3, "h"),
            ],
            2,
            False,
        ),
        (
            [
                Operation(KIND_WRITE, "WDT_KEY", 0x5A, "", 2, "h"),
                Operation(KIND_WRITE, "WDT_FEED", 1, "", 3, "h"),
            ],
            2,
            False,
        ),
    ],
    ids=["empty", "after-key", "wrong-key", "read-keeps-open", "other-write-closes", "feed-closes"],
)
def test_feed_window_opens_on_the_key_and_closes_on_the_next_write(ops, index, expected):
    assert wdt_window_before(ops, index) is expected


def test_intended_state_of_dma_enable_and_feed_kick_is_the_written_bit():
    enable = _ops("DMA_MISSING_ADDR_SNIPPET")[0]
    kick = _ops("WDT_MISSING_KEY_SNIPPET")[0]
    assert intended_state(enable, 0) == 1
    assert intended_state(kick, 0) == 1


def test_dma_enable_lost_while_addr_is_zero_is_reported():
    op = _ops("DMA_MISSING_ADDR_SNIPPET")[0]
    reports = detect_dma_violations(op, pre=0, actual=0, cycle=4, dma_addr=0)
    assert reports == [Violation_Report("DMA_CTRL", 0, 1, 0, 4, 2)]


def test_dma_enable_that_reads_back_one_is_clean():
    op = _ops("DMA_VALID_ENABLE_SNIPPET")[1]
    assert detect_dma_violations(op, pre=0, actual=1, cycle=5, dma_addr=0x80) == []


def test_dma_enable_with_addr_set_is_not_reported_even_if_lost():
    # The config-missing pattern is the only one this check reports.
    op = _ops("DMA_MISSING_ADDR_SNIPPET")[0]
    assert detect_dma_violations(op, pre=0, actual=0, cycle=4, dma_addr=0x80) == []


def test_dma_disable_is_never_reported():
    op = Operation(KIND_WRITE, "DMA_CTRL", 0, "", 2, "h")
    assert detect_dma_violations(op, pre=1, actual=0, cycle=4, dma_addr=0) == []


def test_dma_check_ignores_other_registers_and_reads():
    write_isr = Operation(KIND_WRITE, "UART_ISR", 1, "", 2, "h")
    read_ctrl = Operation(KIND_READ, "DMA_CTRL", 0, "", 2, "h")
    assert detect_dma_violations(write_isr, pre=0, actual=0, cycle=4, dma_addr=0) == []
    assert detect_dma_violations(read_ctrl, pre=0, actual=0, cycle=4, dma_addr=0) == []


def test_dma_check_rejects_values_outside_their_width():
    op = _ops("DMA_MISSING_ADDR_SNIPPET")[0]
    with pytest.raises(ValueError):
        detect_dma_violations(op, pre=0, actual=0, cycle=4, dma_addr=256)
    with pytest.raises(ValueError):
        detect_dma_violations(op, pre=2, actual=0, cycle=4, dma_addr=0)
    with pytest.raises(ValueError):
        detect_dma_violations(op, pre=0, actual=0, cycle=-1, dma_addr=0)


def test_wrong_watchdog_key_leaves_the_window_closed_and_is_reported():
    ops = parse("void h(void) {\n    WDT_KEY = 0x5BU;\n    WDT_FEED = (1U << KICK);\n}\n")
    assert wdt_window_before(ops, 1) is False
    reports = detect_wdt_violations(ops[1], pre=0, actual=0, cycle=3, window_open=False)
    assert reports == [Violation_Report("WDT_FEED", 0, 1, 0, 3, 3)]


def test_key_then_zero_write_closes_the_window_and_is_reported():
    ops = parse("void h(void) {\n    WDT_KEY = 0x5AU;\n    WDT_KEY = 0x00U;\n    WDT_FEED = (1U << KICK);\n}\n")
    assert len(ops) == 3
    assert wdt_window_before(ops, 2) is False
    reports = detect_wdt_violations(ops[2], pre=0, actual=0, cycle=6, window_open=False)
    assert reports == [Violation_Report("WDT_FEED", 0, 1, 0, 6, 4)]


def test_dma_addr_zero_then_enable_is_reported():
    ops = parse("void h(void) {\n    DMA_ADDR = 0U;\n    DMA_CTRL = (1U << ENABLE);\n}\n")
    assert ops[1].reg == "DMA_CTRL"
    reports = detect_dma_violations(ops[1], pre=0, actual=0, cycle=5, dma_addr=0)
    assert reports == [Violation_Report("DMA_CTRL", 0, 1, 0, 5, 3)]


def test_feed_kick_lost_without_the_key_is_reported():
    op = _ops("WDT_MISSING_KEY_SNIPPET")[0]
    reports = detect_wdt_violations(op, pre=0, actual=0, cycle=3, window_open=False)
    assert reports == [Violation_Report("WDT_FEED", 0, 1, 0, 3, 2)]


def test_feed_kick_with_the_window_open_is_not_reported():
    op = _ops("WDT_VALID_FEED_SNIPPET")[1]
    assert detect_wdt_violations(op, pre=0, actual=0, cycle=3, window_open=True) == []


def test_feed_kick_that_reads_back_one_is_clean():
    op = _ops("WDT_MISSING_KEY_SNIPPET")[0]
    assert detect_wdt_violations(op, pre=0, actual=1, cycle=3, window_open=False) == []


def test_wdt_check_ignores_key_writes_and_rmw_on_other_registers():
    key = _ops("WDT_VALID_FEED_SNIPPET")[0]
    other = Operation(KIND_RMW, "UART_ISR", 1, MODE_SET, 2, "h")
    assert detect_wdt_violations(key, pre=0, actual=0, cycle=3, window_open=False) == []
    assert detect_wdt_violations(other, pre=0, actual=0, cycle=3, window_open=False) == []
