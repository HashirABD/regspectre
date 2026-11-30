"""Demo C snippets for the UART_ISR, UART_RDR, UART_CTRL and volatile replays.
Pure Python. This module imports nothing.
"""
DEMO_SNIPPET_NAMES = (
    "ISR_RMW_SNIPPET",
    "ISR_DIRECT_SNIPPET",
    "RDR_DOUBLE_READ_SNIPPET",
    "RDR_SINGLE_READ_SNIPPET",
    "LOCK_MISSING_UNLOCK_SNIPPET",
    "LOCK_UNLOCK_SNIPPET",
    "VOLATILE_STALE_READ_SNIPPET",
    "VOLATILE_READ_SNIPPET",
    "WO_READ_BACK_SNIPPET",
    "WO_WRITE_ONLY_SNIPPET",
    "WO_RMW_SNIPPET",
    "RSVD_WRITE_ONE_SNIPPET",
    "RSVD_WRITE_ZERO_SNIPPET",
    "DMA_MISSING_ADDR_SNIPPET",
    "DMA_VALID_ENABLE_SNIPPET",
    "WDT_MISSING_KEY_SNIPPET",
    "WDT_VALID_FEED_SNIPPET",
)
# Interrupt handler that sets TX_DONE with a read-modify-write. This is the bug.
ISR_RMW_SNIPPET = """void uart_isr(void) {
    UART_ISR |= (1U << TX_DONE);
}
"""
# The same handler written as a direct assignment. This form is safe.
ISR_DIRECT_SNIPPET = """void uart_isr(void) {
    UART_ISR = (1U << TX_DONE);
}
"""
# Interrupt handler that reads UART_RDR twice. The second read sees the register that
# the first read cleared, so the received data is lost. This is the read-to-clear bug.
RDR_DOUBLE_READ_SNIPPET = """void uart_rdr_twice(void) {
    uint8_t first = UART_RDR;
    uint8_t second = UART_RDR;
}
"""
# Interrupt handler that reads UART_RDR once. This is the safe form.
RDR_SINGLE_READ_SNIPPET = """void uart_rdr_once(void) {
    uint8_t first = UART_RDR;
}
"""
# Enables the UART with no unlock sequence. UART_CTRL is protected, so the write is lost.
# This is the missing unlock bug.
LOCK_MISSING_UNLOCK_SNIPPET = """void uart_enable(void) {
    UART_CTRL = (1U << ENABLE);
}
"""
# The same write, preceded by the unlock key. This form is safe.
LOCK_UNLOCK_SNIPPET = """void uart_enable_unlocked(void) {
    UART_LOCK = 0xA5U;
    UART_CTRL = (1U << ENABLE);
}
"""
# Reads UART_ISR twice through a pointer with no volatile. The compiler may reuse the first
# value, so the second read misses a PARITY_ERR set by hardware in between. This is the bug.
VOLATILE_STALE_READ_SNIPPET = """void uart_isr_stale(void) {
    uint32_t *isr = (uint32_t *)0x40001004;
    uint32_t first = *isr;
    uint32_t second = *isr;
}
"""
# The same reads through a volatile pointer. Each read reaches the register. This form is safe.
VOLATILE_READ_SNIPPET = """void uart_isr_fresh(void) {
    volatile uint32_t *isr = (volatile uint32_t *)0x40001004;
    uint32_t first = *isr;
    uint32_t second = *isr;
}
"""
# Sets the write-only FLUSH bit of UART_CMD, then reads UART_CMD back. A write-only bit reads 0,
# so the firmware sees a value that differs from what it wrote. This is the write-only read bug.
WO_READ_BACK_SNIPPET = """void uart_cmd_readback(void) {
    UART_CMD = (1U << FLUSH);
    uint32_t after = UART_CMD;
}
"""
# Sets the same write-only FLUSH bit and never reads the register back. This form is safe.
WO_WRITE_ONLY_SNIPPET = """void uart_cmd_flush(void) {
    UART_CMD = (1U << FLUSH);
}
"""
# Sets the write-only FLUSH bit of UART_CMD with a read-modify-write. The read returns 0 for FLUSH,
# so the write is the stored bits with FLUSH set. Only the FLUSH bit is named, so no reserved bit
# changes and the report is empty. This form is safe.
WO_RMW_SNIPPET = """void uart_cmd_flush_rmw(void) {
    UART_CMD |= (1U << FLUSH);
}
"""
# Writes 1 to reserved bit 3 of UART_CMD. Software must write reserved bits as 0, and the RTL
# stores this one, so it reads back as 1. This is the reserved-bit bug.
RSVD_WRITE_ONE_SNIPPET = """void uart_cmd_reserved(void) {
    UART_CMD = (1U << 3);
}
"""
# Writes 0 to every bit of UART_CMD, so no reserved bit is set. This form is safe.
RSVD_WRITE_ZERO_SNIPPET = """void uart_cmd_clear(void) {
    UART_CMD = 0U;
}
"""
# Enables DMA with no buffer address set. The RTL refuses the enable while DMA_ADDR is 0, so
# DMA_CTRL reads back 0. This is the missing-config bug.
DMA_MISSING_ADDR_SNIPPET = """void dma_start(void) {
    DMA_CTRL = (1U << ENABLE);
}
"""
# Sets the buffer address first, then enables DMA. The enable is accepted and reads back 1.
# This form is safe.
DMA_VALID_ENABLE_SNIPPET = """void dma_start_configured(void) {
    DMA_ADDR = 0x80U;
    DMA_CTRL = (1U << ENABLE);
}
"""
# Feeds the watchdog without writing the feed key first. The RTL ignores the feed, so KICK
# reads back 0. This is the missing-key bug.
WDT_MISSING_KEY_SNIPPET = """void wdt_feed(void) {
    WDT_FEED = (1U << KICK);
}
"""
# Writes the feed key 0x5AU right before the feed. The RTL accepts the feed, so KICK reads back 1.
# This form is safe.
WDT_VALID_FEED_SNIPPET = """void wdt_feed_keyed(void) {
    WDT_KEY = 0x5AU;
    WDT_FEED = (1U << KICK);
}
"""
DEMO_SOURCES = (
    ("ISR_RMW_SNIPPET", ISR_RMW_SNIPPET),
    ("ISR_DIRECT_SNIPPET", ISR_DIRECT_SNIPPET),
    ("RDR_DOUBLE_READ_SNIPPET", RDR_DOUBLE_READ_SNIPPET),
    ("RDR_SINGLE_READ_SNIPPET", RDR_SINGLE_READ_SNIPPET),
    ("LOCK_MISSING_UNLOCK_SNIPPET", LOCK_MISSING_UNLOCK_SNIPPET),
    ("LOCK_UNLOCK_SNIPPET", LOCK_UNLOCK_SNIPPET),
    ("VOLATILE_STALE_READ_SNIPPET", VOLATILE_STALE_READ_SNIPPET),
    ("VOLATILE_READ_SNIPPET", VOLATILE_READ_SNIPPET),
    ("WO_READ_BACK_SNIPPET", WO_READ_BACK_SNIPPET),
    ("WO_WRITE_ONLY_SNIPPET", WO_WRITE_ONLY_SNIPPET),
    ("WO_RMW_SNIPPET", WO_RMW_SNIPPET),
    ("RSVD_WRITE_ONE_SNIPPET", RSVD_WRITE_ONE_SNIPPET),
    ("RSVD_WRITE_ZERO_SNIPPET", RSVD_WRITE_ZERO_SNIPPET),
    ("DMA_MISSING_ADDR_SNIPPET", DMA_MISSING_ADDR_SNIPPET),
    ("DMA_VALID_ENABLE_SNIPPET", DMA_VALID_ENABLE_SNIPPET),
    ("WDT_MISSING_KEY_SNIPPET", WDT_MISSING_KEY_SNIPPET),
    ("WDT_VALID_FEED_SNIPPET", WDT_VALID_FEED_SNIPPET),
)
