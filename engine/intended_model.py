"""Intended_State model for one firmware operation.

intended_state(op, pre) returns the register value the firmware operation was
expected to produce. The value is an int with one bit per register bit, where
bit 0 is the least significant. pre is the register value before the operation.

For an operation that names bit mask M and writes value W:
- Bits outside M keep their pre value.
- Bits inside M of type W1C: 0 if W has the bit set, else pre (write-0 is a no-op).
- Bits inside M of type RO or RTC: pre. Writes to these bits have no effect.
- Bits inside M of type RW or WO: the written bit W. The RW bit is UART_CTRL ENABLE. The WO bit is UART_CMD FLUSH.
- Bits inside M of type RSVD: 0. Software must write reserved bits as 0.

Direct assignment (WRITE): M is the written value, so W = M.
RMW SET (|=): W = pre | M.
RMW CLR (&= ~M): W = pre & ~M.
READ names no bits. Only read-to-clear (RTC) bits change, and they become 0,
because the firmware read is meant to consume them. Other bits keep pre.
"""

from engine.c_parser import KIND_READ, KIND_RMW, KIND_WRITE, MODE_CLR, MODE_SET
from engine.regmap import REGISTERS, UNLOCK_KEY, WDT_FEED_KEY, bit_type

W1C = "W1C"
RTC = "RTC"
RW = "RW"
WO = "WO"
RSVD = "RSVD"


def _written_value(op, pre, full):
    if op.kind == KIND_WRITE:
        return op.mask & full
    if op.kind == KIND_RMW and op.mode == MODE_SET:
        return (pre | op.mask) & full
    if op.kind == KIND_RMW and op.mode == MODE_CLR:
        return (pre & ~op.mask) & full
    raise ValueError(f"no written value for kind {op.kind!r} mode {op.mode!r}")


def intended_state(op, pre):
    """Return the Intended_State of op applied to the pre-operation value pre."""
    width = REGISTERS[op.reg]["width"]
    full = (1 << width) - 1
    if not 0 <= pre <= full:
        raise ValueError(f"pre {pre:#x} does not fit in {width} bits of {op.reg}")

    if op.kind == KIND_READ:
        result = pre
        for i in range(width):
            if bit_type(op.reg, i) == RTC:
                result &= ~(1 << i)
        return result

    written = _written_value(op, pre, full)
    named = op.mask & full
    result = pre
    for i in range(width):
        if not (named >> i) & 1:
            continue
        kind = bit_type(op.reg, i)
        if kind == W1C and (written >> i) & 1:
            result &= ~(1 << i)
        elif kind in (RW, WO):
            result = (result & ~(1 << i)) | (written & (1 << i))
        elif kind == RSVD:
            result &= ~(1 << i)
    return result


def written_value(op, pre):
    """Return the value the firmware puts on the bus for a WRITE or RMW op on pre.

    For a WRITE this is the mask. For an RMW it is pre | mask (SET) or pre & ~mask (CLR),
    using the bus value pre. Bits outside the register width are dropped.
    """
    width = REGISTERS[op.reg]["width"]
    return _written_value(op, pre, (1 << width) - 1)


def lock_window_before(ops, index):
    """Return True when the UART_LOCK unlock window is open just before ops[index].

    A WRITE of the unlock key to UART_LOCK opens the window. The next write of any kind
    closes it. Reads do not change it. Mirrors rtl/uart_ctrl.sv.
    """
    is_open = False
    for op in ops[:index]:
        if op.kind == KIND_READ:
            continue
        is_open = op.kind == KIND_WRITE and op.reg == "UART_LOCK" and (op.mask & 0xFF) == UNLOCK_KEY
    return is_open


def wdt_window_before(ops, index):
    """Return True when the watchdog feed window is open just before ops[index].

    A WRITE of 0x5A to WDT_KEY opens the window. The next write of any kind closes it. Reads do not
    change it. Mirrors rtl/uart_ctrl.sv.
    """
    is_open = False
    for op in ops[:index]:
        if op.kind == KIND_READ:
            continue
        is_open = op.kind == KIND_WRITE and op.reg == "WDT_KEY" and (op.mask & 0xFF) == WDT_FEED_KEY
    return is_open


def reused_reads(ops):
    """Return the indexes of READ operations that a C compiler may serve from an earlier read.

    A READ through a non-volatile pointer alias reuses the value of an earlier read of the same
    register in the same handler, if no write to that register came between them. A volatile
    alias read and a direct register name read always reach the bus. A new handler clears the reuse.
    """
    reused = set()
    loaded = set()
    handler = None
    for index, op in enumerate(ops):
        if op.handler != handler:
            loaded = set()
            handler = op.handler
        if op.kind == KIND_READ:
            if op.via and not op.volatile:
                if op.reg in loaded:
                    reused.add(index)
                else:
                    loaded.add(op.reg)
        else:
            loaded.discard(op.reg)
    return reused