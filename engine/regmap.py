"""Register map for the UART co verification core.

Single source of register and bit metadata for the parser, intended model,
detector, and report writer. The schema is read from rtl/uart_ctrl.rdl by
engine/rdl_parser.py. The names and the REGISTERS shape are the same as before.
"""

from pathlib import Path

from engine.rdl_parser import load_rdl_file

UART_BASE_ADDR = 0x40001000

RDL_PATH = Path(__file__).resolve().parents[1] / "rtl" / "uart_ctrl.rdl"

REGISTERS = load_rdl_file(RDL_PATH, base_addr=UART_BASE_ADDR)

ISR_ADDR = REGISTERS["UART_ISR"]["addr"]
RDR_ADDR = REGISTERS["UART_RDR"]["addr"]
LOCK_ADDR = REGISTERS["UART_LOCK"]["addr"]
CTRL_ADDR = REGISTERS["UART_CTRL"]["addr"]
CMD_ADDR = REGISTERS["UART_CMD"]["addr"]
DMA_ADDR_ADDR = REGISTERS["DMA_ADDR"]["addr"]
DMA_CTRL_ADDR = REGISTERS["DMA_CTRL"]["addr"]
WDT_KEY_ADDR = REGISTERS["WDT_KEY"]["addr"]
WDT_FEED_ADDR = REGISTERS["WDT_FEED"]["addr"]
# A bus write of this value to WDT_KEY opens the feed window for the next bus write. Mirrors rtl/uart_ctrl.sv.
WDT_FEED_KEY = 0x5A
# A DMA_CTRL ENABLE write of 1 is refused while DMA_ADDR is 0. Mirrors rtl/uart_ctrl.sv.
DMA_NO_ADDR = 0

# A bus write to UART_LOCK with this value (bits 7:0) opens the unlock window. The window covers
# the next bus write only. Any other bus write closes it. Mirrors rtl/uart_ctrl.sv.
UNLOCK_KEY = 0xA5

# Registers that take a write only inside the unlock window, mapped to the register that holds the key.
PROTECTED_REGISTERS = {"UART_CTRL": "UART_LOCK"}


def addr_to_name(addr):
    """Look up a register name by its bus address."""
    for name, info in REGISTERS.items():
        if info["addr"] == addr:
            return name
    raise KeyError(f"no register at address {addr:#010x}")


def bit_name_to_index(reg_name, bit_name):
    """Look up a bit index by register name and bit name."""
    bits = REGISTERS[reg_name]["bits"]
    for idx, (name, _) in bits.items():
        if name == bit_name:
            return idx
    raise KeyError(f"no bit named {bit_name!r} in register {reg_name}")


def bit_type(reg_name, bit_index):
    """Query the type of a bit (W1C, RO, RTC, RW, WO, or RSVD) by register name and index."""
    return REGISTERS[reg_name]["bits"][bit_index][1]
