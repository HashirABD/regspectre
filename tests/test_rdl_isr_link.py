"""cocotb tests that link the RDL-derived UART_ISR model to the RTL for bits 0, 1 and 2.

Each test reads the access type of every ISR bit from engine/regmap.py, which is built from
rtl/uart_ctrl.rdl. The expected value after a bus write comes from that access type. If the RDL
changes a bit's access, the expected value changes too, and a bit whose access has no model
in this file fails the test. The RTL itself is not read to decide the expectation.
"""

import cocotb
from cocotb.triggers import RisingEdge

from engine import regmap
from engine.bus_driver import BusDriver

ISR = regmap.REGISTERS["UART_ISR"]
ISR_ADDR = ISR["addr"]
ISR_WIDTH = ISR["width"]


def _expected_target_after_write_one(bit, old):
    """Next value of the written ISR bit after a bus write of 1, from its RDL access type."""
    access = regmap.bit_type("UART_ISR", bit)
    if access == "W1C":
        return 0
    if access == "RO":
        return old
    raise AssertionError(
        f"UART_ISR bit {bit} is {access} in the RDL, but this test models only W1C and RO"
    )


async def _set_all_isr_bits(dut):
    """Set ISR to 0b1111. RX_READY (bit 1) comes from rx_valid. Bits 0, 2 and 3 come from hw_set."""
    dut.rx_data.value = 0x5A
    dut.rx_valid.value = 1
    await RisingEdge(dut.clk)
    dut.rx_valid.value = 0
    dut.hw_set.value = 0b1101
    await RisingEdge(dut.clk)
    dut.hw_set.value = 0


async def _check_isr_bit_write_one(dut, bit):
    """Write 1 to one ISR bit and check its RDL-derived behavior and that its neighbors are untouched."""
    bus = BusDriver(dut)
    await bus.start()
    await _set_all_isr_bits(dut)
    before, _ = await bus.read(ISR_ADDR)
    assert before == 0b1111, f"ISR setup failed: expected 0b1111, got {before:#06b}"

    await bus.write(ISR_ADDR, 1 << bit)
    after, _ = await bus.read(ISR_ADDR)

    expected = 0
    for index in range(ISR_WIDTH):
        old = (before >> index) & 1
        # Neighbors are written 0, so they must keep their old value.
        value = _expected_target_after_write_one(index, old) if index == bit else old
        expected |= value << index
    assert after == expected, (
        f"write 1 to ISR bit {bit}: expected ISR {expected:#06b} from the RDL model, "
        f"got {after:#06b} (before {before:#06b})"
    )


@cocotb.test()
async def test_isr_bit0_tx_done_w1c(dut):
    """Bit 0 TX_DONE is W1C in the RDL: write 1 clears it and bits 1-3 stay as they were."""
    await _check_isr_bit_write_one(dut, 0)


@cocotb.test()
async def test_isr_bit1_rx_ready_ro(dut):
    """Bit 1 RX_READY is RO in the RDL: write 1 leaves it set and bits 0, 2, 3 stay as they were."""
    await _check_isr_bit_write_one(dut, 1)


@cocotb.test()
async def test_isr_bit2_parity_err_w1c(dut):
    """Bit 2 PARITY_ERR is W1C in the RDL: write 1 clears it and bits 0, 1, 3 stay as they were."""
    await _check_isr_bit_write_one(dut, 2)
