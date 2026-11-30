import Link from "next/link";
import { StatusBar } from "../../components/StatusBar";

const CARD_STYLE = {
  background: "var(--surface-raised)",
  border: "1px solid var(--border)",
  borderRadius: "var(--radius)",
  padding: 20,
  display: "grid",
  gap: 8,
} as const;

export default function OverviewPage() {
  return (
    <div>
      <StatusBar connection="idle" current="overview" />
      <main style={{ maxWidth: 960, margin: "0 auto", padding: "48px 24px", display: "grid", gap: 32 }}>
        <section style={{ display: "grid", gap: 16 }}>
          <h1 style={{ fontSize: 36, lineHeight: 1.15, fontWeight: 700, letterSpacing: "-0.02em" }}>
            <span style={{ display: "block", color: "var(--text)" }}>Catch silent hardware register bugs</span>
            <span style={{ display: "block", color: "var(--accent)" }}>before firmware hits real silicon.</span>
          </h1>
          <p style={{ color: "var(--text-muted)", maxWidth: 680 }}>
            RegSpectre replays C firmware register accesses against real SystemVerilog RTL through cocotb and
            Icarus Verilog. Detection is deterministic, and no LLM guesses at results.
          </p>
          <div>
            <Link href="/" className="btn-primary" style={{ display: "inline-block" }}>
              Open Studio
            </Link>
          </div>
        </section>

        <section style={{ display: "grid", gap: 16, gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>W1C Read-Modify-Write (RMW) neighbor wipeout</h2>
            <p style={{ color: "var(--text-muted)" }}>
              On UART_ISR, a read-modify-write writes back the other pending bits as 1. In a write-one-to-clear
              register, those bits are cleared.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              ISR_RMW_SNIPPET, control: ISR_DIRECT_SNIPPET
            </p>
          </article>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>Read-to-Clear (RTC) destructive double-read</h2>
            <p style={{ color: "var(--text-muted)" }}>
              Reading UART_RDR returns the received byte and clears it. A second read returns 0, so the data is lost.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              RDR_DOUBLE_READ_SNIPPET, control: RDR_SINGLE_READ_SNIPPET
            </p>
          </article>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>Protected register written without unlock</h2>
            <p style={{ color: "var(--text-muted)" }}>
              UART_CTRL accepts a write only in the window that the unlock key opens on UART_LOCK. A write made
              without the key is lost, and the report shows the bit that stayed clear.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              LOCK_MISSING_UNLOCK_SNIPPET, control: LOCK_UNLOCK_SNIPPET
            </p>
          </article>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>Missing volatile on a peripheral pointer</h2>
            <p style={{ color: "var(--text-muted)" }}>
              A pointer to UART_ISR without volatile lets the compiler reuse the first read. A bit that hardware sets
              between the two reads is then missed.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              VOLATILE_STALE_READ_SNIPPET, control: VOLATILE_READ_SNIPPET
            </p>
          </article>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>Read of a write-only bit</h2>
            <p style={{ color: "var(--text-muted)" }}>
              FLUSH in UART_CMD is write-only, so it reads 0. Reading it after a write reports the bit the firmware
              set and the value the register returned.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              WO_READ_BACK_SNIPPET, control: WO_WRITE_ONLY_SNIPPET
            </p>
          </article>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>DMA enable without a buffer address</h2>
            <p style={{ color: "var(--text-muted)" }}>
              DMA_CTRL ENABLE is refused while DMA_ADDR is 0. Enabling DMA before setting the buffer address leaves
              ENABLE at 0, and the report names the bit.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              DMA_MISSING_ADDR_SNIPPET, control: DMA_VALID_ENABLE_SNIPPET
            </p>
          </article>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>Watchdog feed without the key</h2>
            <p style={{ color: "var(--text-muted)" }}>
              WDT_FEED is accepted only right after the 0x5A key is written to WDT_KEY. A feed without the key leaves
              KICK at 0 on readback.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              WDT_MISSING_KEY_SNIPPET, control: WDT_VALID_FEED_SNIPPET
            </p>
          </article>
          <article style={CARD_STYLE}>
            <h2 style={{ fontSize: 16, fontWeight: 600 }}>Write 1 to a reserved bit</h2>
            <p style={{ color: "var(--text-muted)" }}>
              Reserved bits 7:1 of UART_CMD must be written 0. A 1 written there reads back as 1, and the report names
              the bit.
            </p>
            <p className="mono" style={{ fontSize: 12, color: "var(--text-muted)" }}>
              RSVD_WRITE_ONE_SNIPPET, control: RSVD_WRITE_ZERO_SNIPPET
            </p>
          </article>
        </section>
      </main>
    </div>
  );
}
