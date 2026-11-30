# RegSpectre demo script

A solo hackathon video by Hashir Abdullah, built with Kiro for Kiroween 2026. Target length is 2:50, and the segments fit the 2.5 to 3 minute range.

## Before recording

- Start the Backend from the repository root: `uvicorn backend.app:app`. It listens on 127.0.0.1:8000.
- Start the Studio: `cd web && npm run start -- -H 127.0.0.1 -p 3000`. Open `http://127.0.0.1:3000`. The pill should read "Live".
- Have a terminal open at the repository root with the virtual environment active.
- Keep the earlier results ready for the proof segment. `pytest -q tests/` and `make -C tests` each take a minute or more, so record their output in advance and cut to the summary lines.
- Run `python tests/mutate_isr.py` once before recording. It was not rerun for the latest commits, so confirm it prints `ALL CHECKS AS EXPECTED`. Do not record it if it fails.
- If the backend is off, the Studio shows the recorded output from `web/public/demo_snapshot.json` and labels it "Recorded". Say so on screen if you use that fallback.

## 0:00 to 0:25: Hook and problem

**Screen:** The Studio, with the `ISR_RMW_SNIPPET` code visible in the editor pane.

**Narration:**
"Firmware drivers pass their unit tests and still break on silicon. Here is one. This handler sets TX_DONE with a read-modify-write. The read-modify-write writes back every other pending bit as 1. On a write-one-to-clear register, that clears OVERRUN_ERR, which nobody asked for. Unit tests on the C side never see it, because the hardware is not in the loop."

## 0:25 to 1:15: Live Studio run

**Screen and narration, in order:**

- **0:25.** Click Run on `ISR_RMW_SNIPPET`.
  "RegSpectre replays this C snippet against the real uart_ctrl SystemVerilog through cocotb and Icarus Verilog."
- **0:35.** Point at the bug card: UART_ISR bit 3, expected 1, actual 0, cycle 3, C line 2.
  "Each report names the bit, the expected and actual values, the clock cycle, and the C line. Here the neighbor bit OVERRUN_ERR was cleared."
- **0:50.** Select `ISR_DIRECT_SNIPPET` and run it. Show the empty report.
  "The safe form is a direct assignment. It sends the same bit and keeps OVERRUN_ERR. The control gives no report, so the report comes from the code, not from the harness."
- **1:00.** Select `DMA_MISSING_ADDR_SNIPPET` and run it. Show the report: DMA_CTRL bit 0, expected 1, actual 0, C line 2.
  "The same engine also covers config-sequence bugs. This handler enables DMA before setting a buffer address. The RTL refuses the enable while DMA_ADDR is 0, so ENABLE reads back 0. These are register-style checks on the same block, not a DMA peripheral."

## 1:15 to 1:55: Live register map inspection

**Screen:** Open `/regmap` in the Studio.

**Narration and actions:**

- **1:15.** "The active register map is read from the same RDL file the engine uses."
  Point at the table: UART_ISR with its W1C bits, UART_RDR as RTC, and the reserved bits of UART_CMD marked RSVD.
- **1:25.** Paste this SystemRDL into the import box:

  ```
  addrmap demo {
      default regwidth = 32;
      default accesswidth = 32;
      reg {
          field { sw = rw; onwrite = woclr; } EVT[0:0] = 0;
          field { sw = r; } READY[1:1] = 0;
          field { sw = w; } KICK[2:2] = 0;
      } DEMO @ 0x0;
  };
  ```

  "The Studio posts the text to the backend, and the same rdl parser returns the access types. EVT is W1C, READY is read-only, and KICK is write-only."
- **1:40.** Change `sw = w` to `sw = q` on the KICK line and show the error line in the status text.
  "A bad access type gives a 422 with the exact line and message. The import is for inspection only. It does not change what the replays use."
- **1:50.** Optional, if time allows: in the terminal, run `curl http://127.0.0.1:8000/api/regmap` and point at the JSON.

## 1:55 to 2:30: Proof it is real RTL

**Screen:** Terminal, with the recorded outputs.

**Narration and actions:**

- **1:55.** "Every verdict comes from deterministic Python on real RTL output. The test counts are in the terminal." Show `pytest -q tests/` with the summary line "510 passed".
- **2:05.** Show `make -C tests` with the summary "TESTS=80 PASS=80 FAIL=0".
- **2:15.** Show `python tests/mutate_dma_wdt.py`. Scroll to the guard mutant lines.
  "This script copies the repo and removes the DMA address guard from the RTL copy. The bug snippet then stops reporting. Removing the watchdog window guard does the same. The reports come from the RTL, not from hardcoded values."
- **2:25.** Show the final line, `ALL CHECKS AS EXPECTED`.

## 2:30 to 2:50: Honest scope and closing

**Screen:** The README "Known limits" section.

**Narration:**
"RegSpectre checks one uart_ctrl block, not a whole chip. A clean result covers only the snippet that was replayed. The DMA and watchdog checks are config-sequence models that I wrote for this project, with no data transfer and no timeout counter. The Hypothesis tests sample inputs, so they are not proofs. Every bug verdict comes from the RTL and deterministic Python, and no language model decides anything. Thanks for watching."

**Final screen:** The README pitch at the top of the repository page.
