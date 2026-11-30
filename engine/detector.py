"""Violation detector for UART_ISR and UART_RDR.

detect_violations compares the Intended_State from intended_state(op, pre) with
an Actual_State read from the RTL. For a read-modify-write on UART_ISR it returns
one Violation_Report for each W1C bit where Intended_State is 1 and Actual_State is 0.
A bit that should have stayed set but was cleared is the loss pattern.

Only W1C bits are reported. RX_READY (bit 1) is read only and hardware controlled,
so it never produces a report. The W1C bit list comes from engine/regmap.py.

detect_rdr_double_reads checks UART_RDR reads inside one Interrupt_Handler. In each
handler the second UART_RDR read is compared with the first. Each bit that was 1
in the first read and 0 in the second read is reported. Reads of other registers
and reads outside any handler are ignored.

detect_violations returns an empty list for every operation other than a
read-modify-write on UART_ISR. That includes direct assignments and plain READs.
"""

from dataclasses import dataclass

from engine.c_parser import KIND_READ, KIND_RMW, KIND_WRITE
from engine.intended_model import intended_state, written_value
from engine.regmap import DMA_NO_ADDR, REGISTERS, bit_type

_ISR_WIDTH = REGISTERS["UART_ISR"]["width"]
_ISR_W1C_BITS = tuple(
    bit for bit in range(_ISR_WIDTH) if bit_type("UART_ISR", bit) == "W1C"
)

_RDR_WIDTH = REGISTERS["UART_RDR"]["width"]
_RDR_RTC_BITS = tuple(
    bit for bit in range(_RDR_WIDTH) if bit_type("UART_RDR", bit) == "RTC"
)


@dataclass
class Violation_Report:
    register: str
    bit: int
    intended: int
    actual: int
    cycle: int
    c_line: int | None = None


def detect_violations(op, pre, actual, cycle):
    """Return one Violation_Report per W1C bit that was intended set and is actually clear.

    op is an Operation, pre is the UART_ISR value before op, actual is the
    UART_ISR value read from the RTL after op, and cycle is the commit cycle of op.
    c_line is copied from op. It is None for raw transaction lists.
    """
    if op.kind != KIND_RMW or op.reg != "UART_ISR":
        return []

    full = (1 << _ISR_WIDTH) - 1
    if not 0 <= actual <= full:
        raise ValueError(f"actual {actual:#x} does not fit in {_ISR_WIDTH} bits of UART_ISR")
    if cycle < 0:
        raise ValueError(f"cycle must be >= 0, got {cycle}")

    intended = intended_state(op, pre)
    reports = []
    for bit in _ISR_W1C_BITS:
        if ((intended >> bit) & 1) == 1 and ((actual >> bit) & 1) == 0:
            reports.append(
                Violation_Report(
                    register=op.reg,
                    bit=bit,
                    intended=1,
                    actual=0,
                    cycle=cycle,
                    c_line=op.c_line,
                )
            )
    return reports


_CTRL_WIDTH = REGISTERS["UART_CTRL"]["width"]


def detect_lock_violations(op, pre, actual, cycle, window_open):
    """Return one Violation_Report per UART_CTRL bit that a write set without the unlock key.

    op is a WRITE or RMW of UART_CTRL, pre is the UART_CTRL value before op, actual is the
    value read back after op, and cycle is the commit cycle of op. window_open says whether the
    UART_LOCK unlock window was open just before op. A write made with the window open is not
    reported here. A bit is reported when the write intended it set (Intended_State 1) and the
    RTL left it clear (actual 0), which is the lost-write pattern.
    """
    if op.reg != "UART_CTRL" or op.kind not in (KIND_WRITE, KIND_RMW) or window_open:
        return []
    full = (1 << _CTRL_WIDTH) - 1
    if not 0 <= actual <= full:
        raise ValueError(f"actual {actual:#x} does not fit in {_CTRL_WIDTH} bits of UART_CTRL")
    if cycle < 0:
        raise ValueError(f"cycle must be >= 0, got {cycle}")
    intended = intended_state(op, pre)
    reports = []
    for bit in range(_CTRL_WIDTH):
        if ((intended >> bit) & 1) == 1 and ((actual >> bit) & 1) == 0:
            reports.append(
                Violation_Report(
                    register=op.reg,
                    bit=bit,
                    intended=1,
                    actual=0,
                    cycle=cycle,
                    c_line=op.c_line,
                )
            )
    return reports


def detect_stale_reads(events):
    """Return one Violation_Report per bit where a reused read differs from the register now.

    events is a sequence of (op, cached, fresh, cycle) tuples, one for each READ that a
    non-volatile alias served from an earlier read. cached is the value the program used.
    fresh is the value the register holds now, which a volatile read would have returned.
    For each bit where the two differ, the report has intended = the fresh bit, actual = the
    cached bit, the cycle of the reused read, and the c_line of op.
    """
    reports = []
    for op, cached, fresh, cycle in events:
        width = REGISTERS[op.reg]["width"]
        full = (1 << width) - 1
        if not 0 <= cached <= full or not 0 <= fresh <= full:
            raise ValueError(f"value does not fit in {width} bits of {op.reg}")
        if cycle < 0:
            raise ValueError(f"cycle must be >= 0, got {cycle}")
        for bit in range(width):
            fresh_bit = (fresh >> bit) & 1
            cached_bit = (cached >> bit) & 1
            if fresh_bit != cached_bit:
                reports.append(
                    Violation_Report(
                        register=op.reg,
                        bit=bit,
                        intended=fresh_bit,
                        actual=cached_bit,
                        cycle=cycle,
                        c_line=op.c_line,
                    )
                )
    return reports


def detect_wo_reads(op, expected, actual, cycle):
    """Return one Violation_Report per write-only bit whose read differs from the firmware's last write.

    op is a READ of a register that has WO bits. expected is the register value the firmware
    last wrote to those bits, from intended_state. actual is the value the read returned. A
    write-only bit reads 0 on the RTL, so a bit the firmware wrote as 1 and then read is reported
    with intended 1 and actual 0. Registers with no WO bits, and writes, return an empty list.
    """
    if op.kind != KIND_READ:
        return []
    width = REGISTERS[op.reg]["width"]
    full = (1 << width) - 1
    if not 0 <= expected <= full or not 0 <= actual <= full:
        raise ValueError(f"value does not fit in {width} bits of {op.reg}")
    if cycle < 0:
        raise ValueError(f"cycle must be >= 0, got {cycle}")
    reports = []
    for bit in range(width):
        if bit_type(op.reg, bit) != "WO":
            continue
        intended_bit = (expected >> bit) & 1
        actual_bit = (actual >> bit) & 1
        if intended_bit != actual_bit:
            reports.append(
                Violation_Report(
                    register=op.reg,
                    bit=bit,
                    intended=intended_bit,
                    actual=actual_bit,
                    cycle=cycle,
                    c_line=op.c_line,
                )
            )
    return reports


def detect_rsvd_writes(op, written, actual, cycle):
    """Return one Violation_Report per reserved bit that was written as 1 and reads back as 1.

    op is a WRITE or RMW. written is the value the firmware put on the bus, from
    intended_model.written_value. actual is the register value read back after the commit.
    A reserved bit has Intended_State 0, so a bit that is 1 in both written and actual is
    reported with intended 0 and actual 1. A reserved bit that the RTL masks reads 0 and is not
    reported. Reads return an empty list.
    """
    if op.kind not in (KIND_WRITE, KIND_RMW):
        return []
    width = REGISTERS[op.reg]["width"]
    full = (1 << width) - 1
    if not 0 <= written <= full or not 0 <= actual <= full:
        raise ValueError(f"value does not fit in {width} bits of {op.reg}")
    if cycle < 0:
        raise ValueError(f"cycle must be >= 0, got {cycle}")
    reports = []
    for bit in range(width):
        if bit_type(op.reg, bit) != "RSVD":
            continue
        if ((written >> bit) & 1) == 1 and ((actual >> bit) & 1) == 1:
            reports.append(
                Violation_Report(
                    register=op.reg,
                    bit=bit,
                    intended=0,
                    actual=1,
                    cycle=cycle,
                    c_line=op.c_line,
                )
            )
    return reports


_DMA_CTRL_WIDTH = REGISTERS["DMA_CTRL"]["width"]
_WDT_FEED_WIDTH = REGISTERS["WDT_FEED"]["width"]


def _check_lost_writes(op, width, pre, actual, cycle):
    """Return the Violation_Reports for each bit the write intended as 1 that reads back 0.

    For these registers the written value is the intent. DMA_CTRL and WDT_FEED are one RW bit each,
    and a direct assignment fully specifies that bit. intended_state would keep the old bit for a
    write that does not name it, for example DMA_CTRL = 0U after an enable, so it is not used here.
    pre and actual must fit in width bits, and cycle must be non-negative.
    """
    if not 0 <= pre < (1 << width) or not 0 <= actual < (1 << width):
        raise ValueError(f"value does not fit in {width} bits of {op.reg}")
    if cycle < 0:
        raise ValueError(f"cycle must be >= 0, got {cycle}")
    intended = written_value(op, pre)
    reports = []
    for bit in range(width):
        if ((intended >> bit) & 1) == 1 and ((actual >> bit) & 1) == 0:
            reports.append(
                Violation_Report(
                    register=op.reg,
                    bit=bit,
                    intended=1,
                    actual=0,
                    cycle=cycle,
                    c_line=op.c_line,
                )
            )
    return reports


def detect_dma_violations(op, pre, actual, cycle, dma_addr):
    """Return a report when a DMA_CTRL ENABLE write of 1 is lost because DMA_ADDR is 0.

    op is a WRITE of DMA_CTRL. pre is the DMA_CTRL value before op. actual is the value read back
    after op. dma_addr is the DMA_ADDR value on the bus before op. A lost enable is reported only
    when dma_addr is 0, which is the config-missing pattern. Other losses are not reported by this
    check. Reads, RMW operations, and other registers return an empty list.
    """
    if op.reg != "DMA_CTRL" or op.kind != KIND_WRITE:
        return []
    if not 0 <= dma_addr <= 0xFF:
        raise ValueError(f"dma_addr {dma_addr:#x} does not fit in 8 bits of DMA_ADDR")
    if dma_addr != DMA_NO_ADDR:
        return []
    return _check_lost_writes(op, _DMA_CTRL_WIDTH, pre, actual, cycle)


def detect_wdt_violations(op, pre, actual, cycle, window_open):
    """Return a report when a WDT_FEED KICK write is lost because the feed key was not written.

    op is a WRITE of WDT_FEED. pre is the WDT_FEED value before op, and actual is the value read
    back after op. window_open says whether the WDT_KEY feed window was open just before op. A
    write made with the window open is not reported here. A bit is reported when the write
    intended it set and the RTL left it clear, which is the missing-key pattern.
    """
    if op.reg != "WDT_FEED" or op.kind != KIND_WRITE or window_open:
        return []
    return _check_lost_writes(op, _WDT_FEED_WIDTH, pre, actual, cycle)


def detect_rdr_double_reads(reads):
    """Return the Violation_Reports for second UART_RDR reads inside each handler.

    reads is a sequence of (op, value, cycle) tuples in program order, one for
    each read operation the firmware performed:
    - op is an Operation. Only READ operations on UART_RDR are used.
    - value is the 8-bit rdata the RTL returned for that read.
    - cycle is the commit cycle of that read.

    Reads are grouped by op.handler. Reads with an empty handler are not inside
    an Interrupt_Handler and are ignored. In each handler the first UART_RDR read
    is the baseline. The second is compared with it, and reads after the second
    are not compared.

    For each read-to-clear bit that was 1 in the first value and 0 in the second,
    the report has register UART_RDR, intended 1, actual 0, the second read's
    cycle, and the second read's c_line.
    """
    reports = []
    read_counts = {}
    first_values = {}
    for op, value, cycle in reads:
        if op.kind != KIND_READ or op.reg != "UART_RDR" or not op.handler:
            continue
        if not 0 <= value < (1 << _RDR_WIDTH):
            raise ValueError(f"value {value:#x} does not fit in {_RDR_WIDTH} bits of UART_RDR")
        if cycle < 0:
            raise ValueError(f"cycle must be >= 0, got {cycle}")

        count = read_counts.get(op.handler, 0) + 1
        read_counts[op.handler] = count
        if count == 1:
            first_values[op.handler] = value
        elif count == 2:
            first = first_values[op.handler]
            for bit in _RDR_RTC_BITS:
                if ((first >> bit) & 1) == 1 and ((value >> bit) & 1) == 0:
                    reports.append(
                        Violation_Report(
                            register=op.reg,
                            bit=bit,
                            intended=1,
                            actual=0,
                            cycle=cycle,
                            c_line=op.c_line,
                        )
                    )
    return reports