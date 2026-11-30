# RegSpectre

RegSpectre is a hardware-firmware co-verification tool. It replays the register accesses that C firmware handlers perform against the real SystemVerilog UART RTL (`rtl/uart_ctrl.sv`), driven through cocotb on Icarus Verilog. It then reports each register bit that changed without the firmware intending it, with the bit index, the C line, and the clock cycle.

Built with Kiro for Kiroween 2026.

## How it works

- `engine/c_parser.py` parses a small C subset into register operations.
- `engine/bus_driver.py` drives the RTL bus through cocotb.
- `engine/detector.py` compares intended and actual register state.
- `backend/` is a local FastAPI service on 127.0.0.1 that runs the engine.
- `web/` is the Studio (Next.js). It shows the engine's reports and holds no verification logic.

Every check in `engine/` is deterministic Python. No LLM call decides whether a bug exists.

## Tier 1 scope

Tier 1 implements two hardware bug classes. Tier 2 adds two more. Each class has a buggy demo snippet and a safe negative control, so eight demo snippets cover the four classes.

1. **W1C Read-Modify-Write (RMW) neighbor wipeout** on `UART_ISR`. `ISR_RMW_SNIPPET` (`UART_ISR |= (1U << TX_DONE);`) is the buggy form. Its negative control is `ISR_DIRECT_SNIPPET` (`UART_ISR = (1U << TX_DONE);`). A read-modify-write writes back the other pending bits as 1, which clears them in a write-one-to-clear register.
2. **Read-to-Clear (RTC) destructive double-read** on `UART_RDR`. `RDR_DOUBLE_READ_SNIPPET` reads `UART_RDR` twice, and the second read sees the cleared value. Its negative control is `RDR_SINGLE_READ_SNIPPET`, which reads once.

3. **Missing unlock on a protected register** on `UART_CTRL`. `LOCK_MISSING_UNLOCK_SNIPPET` writes `UART_CTRL` with no unlock key before it, so the write is lost. Its negative control is `LOCK_UNLOCK_SNIPPET`, which writes `UART_LOCK = 0xA5U;` first. The key opens a window that covers the next bus write only.
4. **Missing volatile on a peripheral pointer** on `UART_ISR`. `VOLATILE_STALE_READ_SNIPPET` reads through a pointer with no `volatile`, and the compiler may reuse the first value, so a bit that hardware sets between the reads is missed. Its negative control is `VOLATILE_READ_SNIPPET`, which declares the pointer `volatile`.
The full project scope is 4 bug classes. Tier 2 adds classes 3 and 4.

A replay covers one snippet on the `uart_ctrl` block. It does not simulate a whole chip, and a clean result does not prove that the UART is correct.

## Register-level DMA and watchdog checks
These are DMA-style and watchdog-style registers on the same `rtl/uart_ctrl.sv` block, and they check config-sequence bugs only. They are not separate peripherals. There is no DMA data transfer and no watchdog timeout counter. The registers are this project's own model, not taken from a real DMA or watchdog IP.
- **DMA missing config.** `DMA_CTRL` ENABLE (bit 0) is refused by the RTL while `DMA_ADDR` is 0. `DMA_MISSING_ADDR_SNIPPET` enables DMA with no address, so ENABLE reads back 0. Its control is `DMA_VALID_ENABLE_SNIPPET`, which sets the address first.
- **Watchdog missing key.** `WDT_FEED` KICK (bit 0) is stored only when the last bus write before it was `WDT_KEY = 0x5AU`. `WDT_MISSING_KEY_SNIPPET` feeds with no key, so KICK reads back 0. Its control is `WDT_VALID_FEED_SNIPPET`.

## Known limits
- **DMA scope.** Only the missing-config case is checked. Changing `DMA_ADDR` while DMA is enabled (config-while-active) is not checked. A lost enable with a nonzero address is not reported by this check.
- **Watchdog scope.** `KICK` is a model, not a timer. It reads 1 only when the most recent bus write was an accepted feed. No timeout or reset behaviour is modelled. The access type is `sw = rw` rather than W1S, because the RDL subset has no W1S.
- **FLUSH and KICK beliefs.** The replay checks what the RTL stores, not hardware pulses. A feed that reads back 1 does not prove that a watchdog reset was armed.
- **DMA guard condition.** `detect_dma_violations` reports a lost `DMA_CTRL` enable only when `DMA_ADDR` is 0 at the write. A lost enable with a nonzero address is not reported by this check.
- **Watchdog guard condition.** `detect_wdt_violations` reports a lost `WDT_FEED` KICK only when the feed window is closed just before the write, which means no `WDT_KEY = 0x5AU` came immediately before it.
- **KICK read-back.** `WDT_FEED` KICK is modelled as `sw = rw` and is cleared by any later bus write. Its read-back is valid only immediately after an accepted feed.
- **`UART_CMD` reserved bits.** Bits 7:1 use the field name `reserved` with no `sw` property. `systemrdl-compiler` rejects `sw = na`, and standard SystemRDL reads the field as `rw`. RegSpectre maps the field to RSVD by its name. This is a documented deviation, and `tests/test_rdl_parser.py` checks it.
- **FLUSH belief.** The `believed` model for `UART_CMD` FLUSH (bit 0) records what firmware believes it wrote. A write of FLUSH sets the belief to 1. The RTL has no storage for FLUSH and reads it as 0, so the check does not confirm that hardware pulsed the flush.
- **Randomized tests.** The Hypothesis property tests sample random inputs. A passing run means no counterexample was found in the sampled cases. It is not a formal proof.

## Run locally

Prerequisites: Python 3 with cocotb 2.x, Hypothesis and pytest; Icarus Verilog; Node.js 22. Install the Backend packages with `pip install -r backend/requirements.txt`, and the Studio packages with `npm install` in `web/`.

Run the Python tests from the repository root:

pytest -q tests/


To regenerate the recorded demo output, run `python3 -m engine.demo run`. It replays every demo snippet and writes `web/public/demo_snapshot.json`.

Start the Backend from the repository root in one terminal. Uvicorn listens on 127.0.0.1 port 8000 by default, so the Backend stays local:

uvicorn backend.app:app


Start the Studio in a second terminal:

cd web && npm test && npm run build && npm run start -- -H 127.0.0.1 -p 3000


Open `http://127.0.0.1:3000`. The Studio reaches the Backend only at `http://127.0.0.1:8000`.

## Project files

- `docs/KIRO_LOG.md`: the build log.
- `.kiro/specs/studio_ui/`: the requirements, design and tasks for the Studio.
