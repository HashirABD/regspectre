"""cocotb tests for the DMA and watchdog registers on the uart_ctrl RTL, and for the four DMA and
watchdog demo snippets replayed through engine.demo.run_c_multi_source.

DMA_CTRL ENABLE is refused while DMA_ADDR is 0. WDT_FEED KICK is stored only after a WDT_KEY write of
0x5A, and any bus write clears it. The engine checks are in tests/test_dma_wdt_engine.py.
"""

import cocotb

from engine.bus_driver import BusDriver
from engine.demo import run_c_multi_source
from engine.regmap import DMA_ADDR_ADDR, DMA_CTRL_ADDR, WDT_FEED_ADDR, WDT_KEY_ADDR
from engine.snippets import (
    DMA_MISSING_ADDR_SNIPPET,
    DMA_VALID_ENABLE_SNIPPET,
    WDT_MISSING_KEY_SNIPPET,
    WDT_VALID_FEED_SNIPPET,
)


async def _start(dut):
    bus = BusDriver(dut)
    await bus.start()
    return bus


@cocotb.test()
async def test_dma_enable_is_refused_while_addr_is_zero(dut):
    """Writing ENABLE=1 with DMA_ADDR at 0 leaves DMA_CTRL reading 0."""
    bus = await _start(dut)
    await bus.write(DMA_CTRL_ADDR, 1)
    value, _ = await bus.read(DMA_CTRL_ADDR)
    assert value == 0, f"enable with no address should read 0, got {value}"


@cocotb.test()
async def test_dma_enable_is_accepted_after_addr_is_set(dut):
    """With DMA_ADDR set to 0x80, ENABLE=1 reads back 1."""
    bus = await _start(dut)
    await bus.write(DMA_ADDR_ADDR, 0x80)
    await bus.write(DMA_CTRL_ADDR, 1)
    enable, _ = await bus.read(DMA_CTRL_ADDR)
    addr, _ = await bus.read(DMA_ADDR_ADDR)
    assert enable == 1, f"enable with an address should read 1, got {enable}"
    assert addr == 0x80, f"DMA_ADDR should read 0x80, got {addr:#x}"


@cocotb.test()
async def test_dma_disable_is_allowed_and_clearing_addr_does_not_disable(dut):
    """Clearing DMA_ADDR leaves an enabled DMA enabled. A write of 0 to DMA_CTRL always disables it."""
    bus = await _start(dut)
    await bus.write(DMA_ADDR_ADDR, 0x80)
    await bus.write(DMA_CTRL_ADDR, 1)
    await bus.write(DMA_ADDR_ADDR, 0)
    still, _ = await bus.read(DMA_CTRL_ADDR)
    assert still == 1, f"clearing DMA_ADDR should not disable DMA, got {still}"
    await bus.write(DMA_CTRL_ADDR, 0)
    off, _ = await bus.read(DMA_CTRL_ADDR)
    assert off == 0, f"a write of 0 should disable DMA, got {off}"


@cocotb.test()
async def test_dma_addr_stores_the_low_eight_bits(dut):
    """DMA_ADDR keeps bits 7:0 of the written value."""
    bus = await _start(dut)
    await bus.write(DMA_ADDR_ADDR, 0x1AB)
    value, _ = await bus.read(DMA_ADDR_ADDR)
    assert value == 0xAB, f"DMA_ADDR should read 0xAB, got {value:#x}"


@cocotb.test()
async def test_wdt_feed_without_key_reads_zero(dut):
    """A feed with no preceding key write reads KICK as 0."""
    bus = await _start(dut)
    await bus.write(WDT_FEED_ADDR, 1)
    value, _ = await bus.read(WDT_FEED_ADDR)
    assert value == 0, f"feed without the key should read 0, got {value}"


@cocotb.test()
async def test_wdt_feed_after_key_reads_one(dut):
    """A feed right after WDT_KEY=0x5A reads KICK as 1."""
    bus = await _start(dut)
    await bus.write(WDT_KEY_ADDR, 0x5A)
    await bus.write(WDT_FEED_ADDR, 1)
    value, _ = await bus.read(WDT_FEED_ADDR)
    assert value == 1, f"feed after the key should read 1, got {value}"


@cocotb.test()
async def test_wdt_window_closes_after_one_bus_write(dut):
    """The key opens the window for one write. A second feed with no key reads 0."""
    bus = await _start(dut)
    await bus.write(WDT_KEY_ADDR, 0x5A)
    await bus.write(WDT_FEED_ADDR, 1)
    await bus.write(WDT_FEED_ADDR, 1)
    value, _ = await bus.read(WDT_FEED_ADDR)
    assert value == 0, f"second feed without a key should read 0, got {value}"


@cocotb.test()
async def test_wdt_read_does_not_close_the_window(dut):
    """Reads between the key and the feed leave the window open."""
    bus = await _start(dut)
    await bus.write(WDT_KEY_ADDR, 0x5A)
    await bus.read(WDT_KEY_ADDR)
    await bus.read(WDT_FEED_ADDR)
    await bus.write(WDT_FEED_ADDR, 1)
    value, _ = await bus.read(WDT_FEED_ADDR)
    assert value == 1, f"a read should not close the window, feed read {value}"


@cocotb.test()
async def test_wdt_wrong_key_does_not_open_the_window(dut):
    """A WDT_KEY write of anything but 0x5A leaves the feed ignored."""
    bus = await _start(dut)
    await bus.write(WDT_KEY_ADDR, 0x5B)
    await bus.write(WDT_FEED_ADDR, 1)
    value, _ = await bus.read(WDT_FEED_ADDR)
    assert value == 0, f"wrong key should leave the feed ignored, got {value}"


@cocotb.test()
async def test_wdt_kick_clears_on_any_other_bus_write(dut):
    """A later write to another register clears a stored KICK."""
    bus = await _start(dut)
    await bus.write(WDT_KEY_ADDR, 0x5A)
    await bus.write(WDT_FEED_ADDR, 1)
    before, _ = await bus.read(WDT_FEED_ADDR)
    await bus.write(DMA_ADDR_ADDR, 0x10)
    after, _ = await bus.read(WDT_FEED_ADDR)
    assert before == 1 and after == 0, f"KICK before {before}, after an unrelated write {after}"


@cocotb.test()
async def test_replay_dma_missing_addr_reports_enable_bit(dut):
    """Enabling DMA with no address reports DMA_CTRL bit 0, intended 1, actual 0, on line 2."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, DMA_MISSING_ADDR_SNIPPET)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("DMA_CTRL", 0, 1, 0, 2)], f"DMA missing-address reports: {got} {text}"


@cocotb.test()
async def test_replay_dma_valid_enable_is_clean(dut):
    """Setting DMA_ADDR before enabling produces no report."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, DMA_VALID_ENABLE_SNIPPET)
    assert reports == [], f"configured DMA enable should be clean, got {text}"


@cocotb.test()
async def test_replay_wdt_missing_key_reports_kick_bit(dut):
    """Feeding with no key reports WDT_FEED bit 0, intended 1, actual 0, on line 2."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, WDT_MISSING_KEY_SNIPPET)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("WDT_FEED", 0, 1, 0, 2)], f"WDT missing-key reports: {got} {text}"


@cocotb.test()
async def test_replay_wdt_valid_feed_is_clean(dut):
    """A key write right before the feed produces no report."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, WDT_VALID_FEED_SNIPPET)
    assert reports == [], f"keyed WDT feed should be clean, got {text}"


WRONG_KEY_SOURCE = "void wdt_wrong_key(void) {\n    WDT_KEY = 0x5BU;\n    WDT_FEED = (1U << KICK);\n}\n"
ADDR_ZERO_SOURCE = "void dma_addr_zero(void) {\n    DMA_ADDR = 0U;\n    DMA_CTRL = (1U << ENABLE);\n}\n"
KEY_THEN_ZERO_SOURCE = (
    "void wdt_key_then_zero(void) {\n    WDT_KEY = 0x5AU;\n    WDT_KEY = 0x00U;\n    WDT_FEED = (1U << KICK);\n}\n"
)


@cocotb.test()
async def test_replay_wrong_watchdog_key_leaves_window_closed(dut):
    """WDT_KEY = 0x5BU does not open the window, so the feed on line 3 reports KICK bit 0 on line 3."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, WRONG_KEY_SOURCE)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("WDT_FEED", 0, 1, 0, 3)], f"wrong-key feed reports: {got} {text}"


@cocotb.test()
async def test_replay_dma_addr_zero_then_enable_reports(dut):
    """DMA_ADDR = 0U followed by an enable reports DMA_CTRL bit 0 on line 3."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, ADDR_ZERO_SOURCE)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("DMA_CTRL", 0, 1, 0, 3)], f"addr-zero enable reports: {got} {text}"


@cocotb.test()
async def test_replay_zero_key_write_between_key_and_feed_closes_window(dut):
    """A WDT_KEY = 0x00U write after the key closes the window, so the feed on line 4 reports."""
    clock = BusDriver(dut)
    await clock.start()
    reports, text = await run_c_multi_source(dut, KEY_THEN_ZERO_SOURCE)
    got = [(r.register, r.bit, r.intended, r.actual, r.c_line) for r in reports]
    assert got == [("WDT_FEED", 0, 1, 0, 4)], f"key-then-zero feed reports: {got} {text}"
