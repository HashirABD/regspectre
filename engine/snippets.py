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
DEMO_SOURCES = (
    ("ISR_RMW_SNIPPET", ISR_RMW_SNIPPET),
    ("ISR_DIRECT_SNIPPET", ISR_DIRECT_SNIPPET),
    ("RDR_DOUBLE_READ_SNIPPET", RDR_DOUBLE_READ_SNIPPET),
    ("RDR_SINGLE_READ_SNIPPET", RDR_SINGLE_READ_SNIPPET),
    ("LOCK_MISSING_UNLOCK_SNIPPET", LOCK_MISSING_UNLOCK_SNIPPET),
    ("LOCK_UNLOCK_SNIPPET", LOCK_UNLOCK_SNIPPET),
    ("VOLATILE_STALE_READ_SNIPPET", VOLATILE_STALE_READ_SNIPPET),
    ("VOLATILE_READ_SNIPPET", VOLATILE_READ_SNIPPET),
)
