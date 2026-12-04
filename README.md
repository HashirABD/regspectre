# RegSpectre

1. **Problem:** Silent register-level hardware-software bugs (W1C wipeouts, RTC double-reads, unlock and feed sequence misses, WO/RSVD misuse) pass unit tests and break on real silicon.
2. **What RegSpectre does:** Replays C firmware snippets against the real SystemVerilog RTL (`rtl/uart_ctrl.sv`) via cocotb and Icarus Verilog, and pinpoints the exact bit, C line, and clock cycle of each violation in a Next.js Studio.
3. **How it is verified:** A 100% deterministic Python engine with zero LLM judgment. 510 pytest tests, 80 cocotb RTL tests, 183 Vitest tests, Hypothesis property tests, and RTL mutation harnesses (`tests/mutate_isr.py`, `tests/mutate_dma_wdt.py`).

RegSpectre is a hardware-firmware co-verification tool. It replays the register accesses that C firmware handlers perform against the real SystemVerilog UART RTL (`rtl/uart_ctrl.sv`), driven through cocotb on Icarus Verilog. It then reports each register bit that changed without the firmware intending it, with the bit index, the C line, and the clock cycle.

Built solo by Hashir Abdullah with Kiro for Kiroween 2026.

**Live demo:** https://regspectre.vercel.app (the free backend sleeps when idle, so the first load can take about 1 minute)

## Studio screenshot

![RegSpectre Studio showing UART_ISR bit 3 OVERRUN_ERR violation](docs/studio_screenshot.png)

## How it works

- `engine/rdl_parser.py` parses SystemRDL register maps into deterministic field and access definitions.
- `engine/c_parser.py` parses a small C subset into register operations.
- `engine/bus_driver.py` drives the RTL bus through cocotb.
- `engine/detector.py` compares intended and actual register state.
- `backend/` is a local FastAPI service on 127.0.0.1 that runs the engine and serves the register-map API.
- `web/` is the Studio (Next.js). It shows the engine's reports and holds no verification logic. The pages are `/` (Studio), `/overview` (a landing page that explains the bug classes and links to the Studio) and `/regmap` (the register map).

Every check in `engine/` is deterministic Python. No LLM call decides whether a bug exists.

## Full verification scope

All 8 bug classes (including write-only/reserved bit misuse and DMA/watchdog sequence checks) and SystemRDL inspection are implemented

1. **[Tier 1] W1C Read-Modify-Write (RMW) neighbor wipeout** on `UART_ISR`. `ISR_RMW_SNIPPET` (`UART_ISR |= (1U << TX_DONE);`) is the buggy form. Its negative control is `ISR_DIRECT_SNIPPET` (`UART_ISR = (1U << TX_DONE);`). A read-modify-write writes back the other pending bits as 1, which clears them in a write-one-to-clear register.
2. **[Tier 1] Read-to-Clear (RTC) destructive double-read** on `UART_RDR`. `RDR_DOUBLE_READ_SNIPPET` reads `UART_RDR` twice, and the second read sees the cleared value. Its negative control is `RDR_SINGLE_READ_SNIPPET`, which reads once.
3. **[Tier 2] Missing unlock on a protected register** on `UART_CTRL`. `LOCK_MISSING_UNLOCK_SNIPPET` writes `UART_CTRL` with no unlock key before it, so the write is lost. Its negative control is `LOCK_UNLOCK_SNIPPET`, which writes `UART_LOCK = 0xA5U;` first. The key opens a window that covers the next bus write only.
4. **[Tier 2] Missing volatile on a peripheral pointer** on `UART_ISR`. `VOLATILE_STALE_READ_SNIPPET` reads through a pointer with no `volatile`, and the compiler may reuse the first value, so a bit that hardware sets between the reads is missed. Its negative control is `VOLATILE_READ_SNIPPET`, which declares the pointer `volatile`.
5. **Write-Only (`WO`) and Reserved (`RSVD`) bit misuse** on `UART_CMD`. `WO_READ_SNIPPET` and `WO_READ_BACK_SNIPPET` catches reading back a write-only command bit (`FLUSH`), while `WO_RMW_SNIPPET` is a safe control, while `RSVD_WRITE_ONE_SNIPPET` flags writing `1` to reserved bits `[7:1]` (paired with `RSVD_WRITE_ZERO_SNIPPET`).

A replay covers one snippet on the `uart_ctrl` block. It does not simulate a whole chip, and a clean result does not prove that the UART is correct.

## Register-level DMA and watchdog checks

These are DMA-style and watchdog-style registers on the same `rtl/uart_ctrl.sv` block, and they check config-sequence bugs only. They are not separate peripherals. There is no DMA data transfer and no watchdog timeout counter. The registers are this project's own model, not taken from a real DMA or watchdog IP.

- **DMA missing config.** `DMA_CTRL` ENABLE (bit 0) is refused by the RTL while `DMA_ADDR` is 0. `DMA_MISSING_ADDR_SNIPPET` enables DMA with no address, so ENABLE reads back 0. Its control is `DMA_VALID_ENABLE_SNIPPET`, which sets the address first.
- **Watchdog missing key.** `WDT_FEED` KICK (bit 0) is stored only when the last bus write before it was `WDT_KEY = 0x5AU`. `WDT_MISSING_KEY_SNIPPET` feeds with no key, so KICK reads back 0. Its control is `WDT_VALID_FEED_SNIPPET`.

## SystemRDL register-map import and Studio inspection

- `GET /api/regmap` serves the active register map from `engine.regmap.REGISTERS` with full bit-level access types (`W1C`, `RTC`, `WO`, `RW`, `RO`, `RSVD`).
- `POST /api/regmap/import` parses pasted SystemRDL source (`engine/rdl_parser.py`) with raw payload limits, threadpool execution, and deterministic line-numbered error reporting.
- The Studio `/regmap` view displays the active register table and lets users paste custom SystemRDL definitions to inspect parsed bitfields live.

## Known limits

- **DMA scope.** Only the missing-config case is checked. A lost `DMA_CTRL` enable is reported only when `DMA_ADDR` is 0 at the write. Config-while-active (changing `DMA_ADDR` while DMA is enabled) is not checked, and a lost enable with a nonzero address is not reported.
- **Watchdog scope.** `KICK` is a model, not a timer. The detector reports a lost `WDT_FEED` KICK only when the feed window is closed just before the write, which means no `WDT_KEY = 0x5AU` came immediately before it. No timeout or reset is modelled. The access type is `sw = rw` rather than W1S, because the RDL subset has no W1S.
- **KICK read-back.** `WDT_FEED` KICK is modelled as `sw = rw` and is cleared by any later bus write. Its read-back is valid only immediately after an accepted feed.
- **FLUSH and KICK beliefs.** The replay checks what the RTL stores, not hardware pulses. A feed that reads back 1 does not prove that a watchdog reset was armed.
- **`UART_CMD` reserved bits.** Bits 7:1 use the field name `reserved` with no `sw` property. `systemrdl-compiler` rejects `sw = na`, and standard SystemRDL reads the field as `rw`. RegSpectre maps the field to RSVD by its name. This is a documented deviation, and `tests/test_rdl_parser.py` checks it.
- **FLUSH belief.** The `believed` model for `UART_CMD` FLUSH (bit 0) records what firmware believes it wrote. A write of FLUSH sets the belief to 1. The RTL has no storage for FLUSH and reads it as 0, so the check does not confirm that hardware pulsed the flush.
- **Randomized tests.** The Hypothesis property tests sample random inputs. A passing run means no counterexample was found in the sampled cases. It is not a formal proof.

## Verify it yourself

From the repository root, with the virtual environment active:

- `pytest -q tests/` runs the Python tests.
- `make -C tests` runs the cocotb RTL tests on Icarus Verilog.
- `python tests/mutate_isr.py` removes RTL and schema guards from copies of the UART_ISR block and checks that the link tests catch each one.
- `python tests/mutate_dma_wdt.py` does the same for the DMA guard and the watchdog window guard, and checks that the demo snippets stop reporting.

In `web/`, `npm test` runs the Vitest suite.

## Run locally

Prerequisites: Python 3 with cocotb 2.x, Hypothesis and pytest; Icarus Verilog; Node.js 22. Install the Backend packages with `pip install -r backend/requirements.txt`, and the Studio packages with `npm install` in `web/`.
On Windows, use WSL with Ubuntu and run every command below inside it. Create a virtual environment once with `python3 -m venv ~/.venv`, and activate it in each new terminal with `source ~/.venv/bin/activate` before running `pip`, `pytest` or `uvicorn`.

To regenerate the recorded demo output, run `python3 -m engine.demo run`. It replays every demo snippet and writes `web/public/demo_snapshot.json`.

Start the Backend from the repository root in one terminal. Uvicorn listens on 127.0.0.1 port 8000 by default, so the Backend stays local:

uvicorn backend.app:app

Start the Studio in a second terminal:

cd web && npm test && npm run build && npm run start -- -H 127.0.0.1 -p 3000

Open `http://127.0.0.1:3000`. By default the Studio reaches the Backend at `http://127.0.0.1:8000`; set `NEXT_PUBLIC_BACKEND_URL` before `npm run build` to point it elsewhere (it is baked in at build time). To let a deployed Studio call the Backend, set `CORS_ORIGINS` on the Backend to a comma-separated list of the extra allowed origins. The register map page is at `/regmap`.

## Project files

- `docs/KIRO_LOG.md`: the build log.
- `docs/DEMO_SCRIPT.md`: the 2.5 to 3 minute demo video script.
- `.kiro/specs/studio_ui/`: the requirements, design and tasks for the Studio.
- `.kiro/hooks/verify-rtl-and-engine-on-save.json`: a Kiro PostFileSave hook that runs the pytest suite whenever an RTL or engine file is saved.
- `.kiro/mcp/verify_server.py`: a stdio MCP server, registered in `.kiro/settings/mcp.json`, that lets Kiro run deterministic RTL verification.
- `.kiro/steering/`: the steering rules for MMIO and RegSpectre.