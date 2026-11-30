"""cocotb tests for the UART_LOCK unlock window on the uart_ctrl RTL, and for the lock and volatile
replays through engine.demo.run_c_multi_source.

The window rule: writing 0xA5 to UART_LOCK opens the window. The next bus write to any register
closes it. A write to UART_CTRL is accepted only while the window is open. Reads do not change it.
The engine checks for these replays are in tests/test_lock_volatile_engine.py.
"""

import cocotb

from engine.bus_driver import BusDriver
from engine.demo import run_c_multi_source
from engine.regmap import CTRL_ADDR, ISR_ADDR, LOCK_ADDR, UNLOCK_KEY
from engine.snippets import (
    LOCK_MISSING_UNLOCK_SNIPPET,
    LOCK_UNLOCK_SNIPPET,
    VOLATILE_READ_SNIPPET,
    VOLATILE_STALE_READ_SNIPPET,
)


async def _start(dut):
    bus = BusDriver(dut)
    await bus.start()
    return bus


@cocotb.test()
async def test_ctrl_write_without_key_is_dropped(dut):
    """A UART_CTRL write with no unlock key before it leaves ENABLE clear."""
    bus = await _start(dut)
    await bus.write(CTRL_ADDR, 1)
    value, _ = await bus.read(CTRL_ADDR)
    assert value == 0, f"UART_CTRL write without the key should be dropped, got {value}"


@cocotb.test()
async def test_key_opens_window_for_the_next_write(dut):
    """The unlock key opens the window, and the next UART_CTRL write lands."""
    bus = await _start(dut)
    await bus.write(LOCK_ADDR, UNLOCK_KEY)
    lock, _ = await bus.read(LOCK_ADDR)
    assert lock == 1, f"UART_LOCK should read 1 after the key, got {lock}"
    await bus.write(CTRL_ADDR, 1)
    value, _ = await bus.read(CTRL_ADDR)
    assert value == 1, f"UART_CTRL write inside the window should land, got {value}"


@cocotb.test()
async def test_window_covers_one_write_only(dut):
    """After the window's write, a second UART_CTRL write without the key is dropped."""
    bus = await _start(dut)
    await bus.write(LOCK_ADDR, UNLOCK_KEY)
    await bus.write(CTRL_ADDR, 1)
    await bus.write(CTRL_ADDR, 0)
    value, _ = await bus.read(CTRL_ADDR)
    assert value == 1, f"second UART_CTRL write should be dropped, ENABLE={value}"
    lock, _ = await bus.read(LOCK_ADDR)
    assert lock == 0, f"window should be closed after its write, UART_LOCK={lock}"


@cocotb.test()
async def test_other_bus_write_closes_window(dut):
    """A write to UART_ISR between the key and UART_CTRL closes the window."""
    bus = await _start(dut)
    await bus.write(LOCK_ADDR, UNLOCK_KEY)
    await bus.write(ISR_ADDR, 0)
    await bus.write(CTRL_ADDR, 1)
    value, _ = await bus.read(CTRL_ADDR)
    assert value == 0, f"UART_CTRL write after an ISR write should be dropped, ENABLE={value}"


@cocotb.test()
async def test_wrong_key_does_not_open_window(dut):
    """Writing a value other than the unlock key to UART_LOCK leaves UART_CTRL protected."""
    bus = await _start(dut)
    await bus.write(LOCK_ADDR, 0x5A)
    await bus.write(CTRL_ADDR, 1)
    value, _ = await bus.read(CTRL_ADDR)
    assert value == 0, f"wrong key should not open the window, ENABLE={value}"


@cocotb.test()
async def test_read_does_not_close_window(dut):
    """A bus read between the key and UART_CTRL leaves the window open."""
    bus = await _start(dut)
    await bus.write(LOCK_ADDR, UNLOCK_KEY)
    await bus.read(ISR_ADDR)
    await bus.write(CTRL_ADDR, 1)
    value, _ = await bus.read(CTRL_ADDR)
    assert value == 1, f"a read should not close the window, ENABLE={value}"


@cocotb.test()
async def test_replay_missing_unlock_reports_enable_bit(dut):
    """The snippet that writes UART_CTRL with no unlock reports ENABLE, intended 1, actual 0."""
    clock = BusDriver(dut)
    await clock.start()
    trace = {}
    reports, text = await run_c_multi_source(dut, LOCK_MISSING_UNLOCK_SNIPPET, trace=trace)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("UART_CTRL", 0, 1, 0, 2)], f"missing-unlock reports: {got}"
    assert trace["replayed_state"] is None


@cocotb.test()
async def test_replay_unlock_sequence_is_clean(dut):
    """The same write after the unlock key produces no report."""
    clock = BusDriver(dut)
    await clock.start()
    trace = {}
    reports, text = await run_c_multi_source(dut, LOCK_UNLOCK_SNIPPET, trace=trace)
    assert reports == [], f"unlocked write should be clean, got {text}"
    assert [op["reg"] for op in trace["ops"]] == ["UART_LOCK", "UART_CTRL"]
    assert trace["ops"][1]["actual"] == 1


@cocotb.test()
async def test_replay_volatile_stale_read_reports_parity_bit(dut):
    """A non-volatile alias reuses the first read, so PARITY_ERR set in between is missed."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, VOLATILE_STALE_READ_SNIPPET)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("UART_ISR", 2, 1, 0, 4)], f"stale-read reports: {got}"


@cocotb.test()
async def test_replay_volatile_reads_are_clean(dut):
    """Reads through a volatile alias each reach the register, so the second read sees PARITY_ERR."""
    clock = BusDriver(dut)
    await clock.start()
    trace = {}
    reports, text = await run_c_multi_source(dut, VOLATILE_READ_SNIPPET, trace=trace)
    assert reports == [], f"volatile reads should be clean, got {text}"
