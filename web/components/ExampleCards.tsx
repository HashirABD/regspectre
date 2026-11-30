// The example cards shown before the first run. Each card loads its demo snippet through the existing onSelect handler.
const EXAMPLES = [
  {
    name: "ISR_RMW_SNIPPET",
    title: "W1C neighbor wipeout",
    description: "A read-modify-write of UART_ISR wipes a pending neighbor bit.",
  },
  {
    name: "RDR_DOUBLE_READ_SNIPPET",
    title: "RTC double-read loss",
    description: "The second read of UART_RDR returns 0, so the received byte is lost.",
  },
  {
    name: "ISR_DIRECT_SNIPPET",
    title: "Safe direct write control",
    description: "A direct write to UART_ISR leaves the pending neighbor bit set.",
  },
  {
    name: "LOCK_MISSING_UNLOCK_SNIPPET",
    title: "Write without unlock",
    description: "UART_CTRL is written without the unlock key first, so the write is lost.",
  },
  {
    name: "VOLATILE_STALE_READ_SNIPPET",
    title: "Stale read without volatile",
    description: "A second read through a non-volatile pointer reuses the first value and misses a bit set in between.",
  },
  {
    name: "WO_READ_BACK_SNIPPET",
    title: "Read of a write-only bit",
    description: "FLUSH in UART_CMD is write-only and reads 0, so reading it back does not return the written 1.",
  },
  {
    name: "RSVD_WRITE_ONE_SNIPPET",
    title: "Write 1 to a reserved bit",
    description: "Reserved bit 3 of UART_CMD must be written 0. Writing 1 leaves it set on readback.",
  },
  {
    name: "DMA_MISSING_ADDR_SNIPPET",
    title: "DMA enable without a buffer address",
    description: "DMA_CTRL ENABLE is set while DMA_ADDR is 0, so the RTL refuses it and ENABLE reads back 0.",
  },
  {
    name: "WDT_MISSING_KEY_SNIPPET",
    title: "Watchdog feed without the key",
    description: "WDT_FEED is written without the 0x5A key first, so the RTL ignores the feed and KICK reads back 0.",
  },
];

export function ExampleCards(props: { onSelect: (name: string) => void }) {
  return (
    <section aria-label="Example snippets">
      <div className="example-card-grid">
        {EXAMPLES.map((example) => (
          <button
            key={example.name}
            type="button"
            className="example-card"
            onClick={() => props.onSelect(example.name)}
          >
            <span className="mono">{example.name}</span>
            <span>{example.title}</span>
            <span className="example-card-description">{example.description}</span>
          </button>
        ))}
      </div>
    </section>
  );
}
