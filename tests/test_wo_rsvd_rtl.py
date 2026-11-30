"""cocotb tests for write-only (WO) and reserved (RSVD) bits of UART_CMD on the uart_ctrl RTL,
and for the WO and RSVD demo snippets replayed through engine.demo.run_c_multi_source.

UART_CMD bit 0 (FLUSH) is write-only, so it reads 0. Bits 7:1 are reserved, and the RTL stores
what software writes to them. The engine checks for these are in tests/test_wo_rsvd_engine.py.
"""

import cocotb

from engine.bus_driver import BusDriver
from engine.demo import run_c_multi_source
from engine.regmap import CMD_ADDR
from engine.snippets import (
    RSVD_WRITE_ONE_SNIPPET,
    RSVD_WRITE_ZERO_SNIPPET,
    WO_READ_BACK_SNIPPET,
    WO_RMW_SNIPPET,
    WO_WRITE_ONLY_SNIPPET,
)


async def _start(dut):
    bus = BusDriver(dut)
    await bus.start()
    return bus


@cocotb.test()
async def test_wo_bit_reads_zero_after_it_is_written(dut):
    """Writing FLUSH=1 to UART_CMD reads back 0, because bit 0 is write-only."""
    bus = await _start(dut)
    await bus.write(CMD_ADDR, 0b0001)
    value, _ = await bus.read(CMD_ADDR)
    assert value == 0, f"write-only FLUSH bit should read 0, got {value:#010b}"


@cocotb.test()
async def test_reserved_bits_store_what_is_written(dut):
    """Bits 7:1 are stored as written, so a 1 in bit 3 reads back as 1."""
    bus = await _start(dut)
    await bus.write(CMD_ADDR, 0b0000_1000)
    value, _ = await bus.read(CMD_ADDR)
    assert value == 0b0000_1000, f"reserved bit 3 should read back 1, got {value:#010b}"


@cocotb.test()
async def test_writing_zero_clears_reserved_bits(dut):
    """A later write of 0 clears the stored reserved bits."""
    bus = await _start(dut)
    await bus.write(CMD_ADDR, 0b0000_1000)
    await bus.write(CMD_ADDR, 0)
    value, _ = await bus.read(CMD_ADDR)
    assert value == 0, f"after writing 0, UART_CMD should read 0, got {value:#010b}"


@cocotb.test()
async def test_wo_bit_reads_zero_while_reserved_bits_read_back(dut):
    """With FLUSH and reserved bits written together, only the reserved bits read back."""
    bus = await _start(dut)
    await bus.write(CMD_ADDR, 0b0000_1111)
    value, _ = await bus.read(CMD_ADDR)
    assert value == 0b0000_1110, f"expected 0b1110 (FLUSH reads 0), got {value:#010b}"


@cocotb.test()
async def test_replay_wo_read_back_reports_flush_bit(dut):
    """Writing FLUSH and reading UART_CMD back reports bit 0, intended 1, actual 0, on line 3."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, WO_READ_BACK_SNIPPET)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("UART_CMD", 0, 1, 0, 3)], f"write-only read-back reports: {got}"


@cocotb.test()
async def test_replay_wo_write_only_is_clean(dut):
    """Writing FLUSH without reading it back produces no report."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, WO_WRITE_ONLY_SNIPPET)
    assert reports == [], f"write-only write should be clean, got {text}"


@cocotb.test()
async def test_replay_wo_rmw_is_clean_and_sets_flush_in_the_write(dut):
    """UART_CMD |= (1U << FLUSH) reads 0 first, then writes FLUSH. No report, and the RMW writes 1."""
    clock = BusDriver(dut)
    await clock.start()
    trace = {}
    reports, text = await run_c_multi_source(dut, WO_RMW_SNIPPET, trace=trace)
    assert reports == [], f"write-only RMW should be clean, got {text}"
    ops = trace["ops"]
    assert [(o["kind"], o["reg"], o["mode"], o["mask"], o["pre"]) for o in ops] == [
        ("RMW", "UART_CMD", "SET", 1, 0),
    ], f"unexpected RMW trace: {ops}"
    assert ops[0]["actual"] == 0, f"FLUSH reads 0 after the write, got {ops[0]['actual']}"


@cocotb.test()
async def test_replay_rsvd_write_one_reports_reserved_bit(dut):
    """Writing 1 to reserved bit 3 reports bit 3, intended 0, actual 1, on line 2."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, RSVD_WRITE_ONE_SNIPPET)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("UART_CMD", 3, 0, 1, 2)], f"reserved write-one reports: {got}"


@cocotb.test()
async def test_replay_rsvd_write_zero_is_clean(dut):
    """Writing 0 to every bit of UART_CMD produces no report."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, RSVD_WRITE_ZERO_SNIPPET)
    assert reports == [], f"reserved write-zero should be clean, got {text}"
