# Kiro usage log

Every prompt given to Kiro for this project is recorded here, with the date and the result.

## 2026-11-15

Created the steering files regspectre.md and mmio_rules.md.

## Earlier work, reconstructed from git history

These entries are summaries of the prompts, not verbatim text. The commit hash is the evidence. Exact dates are in git log.

Requirements for the uart_core spec were written by the Kiro Spec agent and revised twice. Commits 5b34acc (requirements v2) and d0d9473 (requirements v3).

Design for the uart_core spec was written by the Kiro Spec agent and revised once. Commits 0a74cef (design v1) and 4a6c044 (design v2).

Tasks list with 10 tasks was written by the Kiro Spec agent. Commit 1304d9e (tasks v1).

Task 1, Kiro wrote rtl/uart_ctrl.sv and it compiled. Commit 54f33ef.

Task 1, Kiro wrote the cocotb tests in tests/test_uart_ctrl.py. Commit c2a9c88.

Task 1d, Kiro added overrun and same cycle tests, 11 cocotb tests passing in total. Commit 33490c6.

## 2026-11-15, Task 2

Prompt summary, run task 2 of tasks.md only, create engine/regmap.py and tests/test_engine_unit.py with regmap tests, no BOM, LF line endings, stop after the step.

Result. Kiro wrote conftest.py and tests/test_engine_unit.py, but engine/regmap.py was empty (0 bytes) and Kiro stopped with an upgrade message, so its free usage limit was most likely reached. The cause is not confirmed. The regmap.py code that Kiro had shown in its own command was written into the file from the Ubuntu terminal, and checked against the register map in design.md. 13 regmap tests pass. Commit e702d88.

## 2026-11-16, Task 3 part A

Prompt summary, run task 3 of tasks.md part A only, create engine/bus_driver.py with a BusDriver class (write, read, rmw, cycle stamps), no tests, no Makefile change, no BOM, LF line endings, stop after the step.

Result. Kiro read rtl/uart_ctrl.sv and tests/test_uart_ctrl.py first, then wrote engine/bus_driver.py (3234 bytes, no BOM, no CRLF, syntax checked with python3 -m ast). The code has not been run against the RTL yet, that happens in part B with the cocotb tests. Kiro wrongly said task 2 was unverified, but task 2 was verified by hand (13 tests pass, commit e702d88). Credits used for this run, 1.65 (credits arrived from the Devpost form). Commit cdb6b9e.

## 2026-11-16, Task 3 part B1

Prompt summary, run task 3 of tasks.md part B1 only, edit only engine/bus_driver.py, add an optional seed argument with seeded hw_set stimulus (each bit set with probability 1 in 8), a hw_log of (cycle, value), reset clearing hw_log, and an idle(n) method, no tests, no Makefile change, no BOM, LF line endings, stop after the step.

Result. Kiro rewrote engine/bus_driver.py (4914 bytes, no BOM, no CRLF, syntax checked with python3 -m ast, file read back to verify). The hw_set width of 4 bits was checked by hand against rtl/uart_ctrl.sv. The code has not been run against the RTL yet. Kiro raised one open point, reset does not reseed the random generator, so a second reset on the same driver continues the sequence. This will be fixed in a small follow up prompt. Credits used for this run, 1.46. Commit 66e16ca.

## 2026-11-16, Task 3 part B1 follow up

Prompt summary, small follow up on engine/bus_driver.py only, store the seed and reseed the random generator inside reset so every reset restarts the same hw_set sequence, update docstrings, no other behavior change, no BOM, LF line endings, stop after the step.

Result. Kiro applied four exact string replacements (each had to match once), file is now 5261 bytes, no BOM, no CRLF, syntax checked with python3 -m ast. Not yet run against the RTL, that happens in part B2. Credits used for this run, 1.24.

## 2026-11-16, Task 3 part B2a

Prompt summary, run task 3 of tasks.md part B2a only, add the PYTHONPATH export and test_bus_driver module to tests/Makefile, create tests/test_bus_driver.py with two tests (read plus W1C write, and cycle stamps for write, read, rmw and idle), Kiro must not run make, no BOM, LF line endings, stop after the step.

Result. Kiro edited tests/Makefile with exact string replacements and wrote tests/test_bus_driver.py (1780 bytes, no BOM, no CRLF, syntax checked). The simulation was run by hand in the Ubuntu terminal with cd tests and make, and all 13 cocotb tests pass (11 test_uart_ctrl and 2 test_bus_driver). This is the first run of bus_driver.py against the RTL. Seeded hw_set determinism, the rmw bug scenario and RDR read to clear are not tested yet, they come in part B2b. Credits used for this run, 0.75.

## 2026-11-16, Task 3 part B2b

Prompt summary, run task 3 of tasks.md part B2b only, edit only tests/test_bus_driver.py, keep the two existing tests, add four tests (rmw SET wipes the neighbor bit, direct write keeps the neighbor bit, RDR read to clear through the driver with rx_valid and rx_data driven from dut, seed determinism with reset reseeding), Kiro must not run make, no BOM, LF line endings, stop after the step.

Result. Kiro appended four tests (file is now 4907 bytes, no BOM, no CRLF, syntax checked). The simulation was run by hand in the Ubuntu terminal with cd tests and make, and all 17 cocotb tests pass (11 test_uart_ctrl and 6 test_bus_driver). The rmw test shows the hero bug on the real RTL, ISR |= bit 0 also clears the pending bit 3. Task 3 is complete. Credits used for this run, 0.66.

## 2026-11-16, Task 4 C subset parser

Prompt summary, run task 4 of tasks.md only, read the parser section of design.md and regmap.py, create engine/c_parser.py (Operation dataclass, ParseError, parse function in plain Python, no new package) and add parser unit tests to tests/test_engine_unit.py, Kiro must not run pytest, no BOM, LF line endings, stop after the step.

Result. Kiro wrote engine/c_parser.py (12195 bytes) and 24 parser tests next to the 13 regmap tests. Kiro followed the design and added the handler field to Operation and a SymbolError subclass of ParseError. Kiro only ran syntax checks, so a real bug was missed. The tokenizer produced lowercase token kinds (num, id, op) while the parser compared against uppercase (NUM, ID, OP), so 15 of 37 tests failed when run by hand with pytest, and the failing ones were exactly the tests that expect valid snippets to parse. Credits used for this run, 6.26. The 46 minute run time was mostly waiting for popup approval.

## 2026-11-16, Task 4 fix

Prompt summary, fix the token kind case in _tokenize only (m.lastgroup.upper()), then run pytest tests/test_engine_unit.py once and report the counts.

Result. One line changed in engine/c_parser.py. 37 of 37 tests pass (13 regmap and 24 parser). Checked again by hand, 37 pytest pass, 17 of 17 cocotb pass (uart_ctrl and bus_driver) and 1 of 1 smoke pass. Lesson, run make clean when switching TARGET, otherwise a stale sim_build runs the wrong toplevel. Credits used for the fix, 1.81.

## 2026-11-16, Task 5 intended state model

Prompt summary, run task 5 of tasks.md only, read the intended state section of design.md, regmap.py and the Operation dataclass, create engine/intended_model.py with intended_state(op, pre) (bits outside the named mask keep pre, W1C bits inside the mask follow write semantics, handle WRITE, RMW SET, RMW CLR and READ), add intended model unit tests to tests/test_engine_unit.py, Kiro runs pytest once and reports the counts, no BOM, LF line endings, stop after the step.

Result. Kiro wrote engine/intended_model.py (2056 bytes) and 13 intended tests next to the 37 existing tests. Kiro's first write was cut off after the import line, Kiro noticed that the tests were missing, appended them again and ran pytest once. 50 of 50 pass, checked again by hand, 50 pytest, 17 of 17 cocotb and 1 of 1 smoke. The design does not define the rule for READ operations, so Kiro chose that a read of UART_RDR clears its read to clear bits in the intended state, otherwise every single RDR read would look like a violation. The hero bug case is covered, pre 0b1001 with UART_ISR |= bit 0 gives intended 0b1000 while the real RTL gives 0b0000. Credits used for this run, 3.33.

## Task 6 part A, detector.py (summary)
Prompt summary: create engine/detector.py with Violation_Report and a function that reports every bit intended 1 and actual 0 on a UART_ISR read modify write, add 10 detector tests, run pytest once.
Result: engine/detector.py created and 10 detector tests added, Kiro reported 60 passed.
Problems seen: the first write of detector.py put a copy of the test file into it, the next two writes left it empty, and the fourth attempt with try and catch worked. Cause not confirmed. The test file hash still matched the 50 test version after those attempts.
Verified by hand in Ubuntu, pytest 60 passed, cocotb TESTS=17 PASS=17, smoke TESTS=1 PASS=1, git status showed only detector.py and test_engine_unit.py.
Open issue found in review, detector also reports bit 1 (RX_READY, read only) which could be a false positive. To be fixed before part B.
Credits used, about 5.23 for this run. Code commit 4515626.

## Task 6 part A fix, detector reports only W1C bits (summary)
Prompt summary: change engine/detector.py so only W1C bits of UART_ISR (taken from engine/regmap.py bit types, not hard coded) can produce a Violation_Report, so RX_READY bit 1 is never reported. Update the old bit 1 test, add 4 new detector tests (pre 0b0010 gives none, pre 0b1011 gives bit 3 only, actual wider than 4 bits raises ValueError, negative cycle raises ValueError), run pytest once.
Reason: found in my review of the first detector, the prompt said every bit and that would have given a possible false positive on a read only bit. The wording mistake was in my prompt, not in Kiro.
Result: Kiro reported 64 passed. All writes landed on the first try this time and sizes on disk were not zero.
Verified by hand in Ubuntu, pytest 64 passed, cocotb TESTS=17 PASS=17, smoke TESTS=1 PASS=1, git status showed only detector.py and test_engine_unit.py.
Not yet proven, the detector has only seen hand written actual values, not values from the real RTL. That comes in Task 8.
Credits used, about 2.94 for this run. Code commit 36afa9b.

## Task 6 part B, RDR double read detection (summary)
Prompt summary: add RDR double read detection per bit to engine/detector.py, reusing Violation_Report, keep detect_violations unchanged, a single read gives no report, add RDR detector tests, run pytest once. Kiro was told to pick the simplest reading if the design left the input format unclear and to say which rule it chose.
Result: Kiro added detect_rdr_double_reads(reads) taking a list of (op, value, cycle) tuples in program order, grouped by op.handler. The second UART_RDR read in a handler is compared with the first, and each read to clear bit that was 1 in the first value and 0 in the second is reported. Reads outside a handler are ignored and a third read is not compared. 11 new detector rdr tests added. Kiro reported 75 passed. All writes landed on the first try.
Choices made by Kiro, not defined by the design, the input tuple format, grouping by handler name only, and ignoring reads after the second. Kiro read design.md only with grep, so exact match with the design text is not confirmed by me.
Known gap, two separate invocations of the same handler name would be grouped together and could give a false positive. To keep in mind for Task 8.
Verified by hand in Ubuntu, pytest 75 passed, cocotb TESTS=17 PASS=17, smoke TESTS=1 PASS=1, git status showed only detector.py and test_engine_unit.py.
Not yet proven, the detector has not seen reads from the real RTL. That comes in Task 8.
Credits used, about 3.33 for this run. Code commit de77dfc.

## Task 7, engine/report.py JSON writer (summary)
Prompt summary: create engine/report.py that turns a list of Violation_Report objects into the JSON format from design.md, deterministic output, standard library only, add report tests, run pytest once. Kiro was told to pick the simplest reading where the design is unclear and to say which rule it chose.
Result: Kiro added report_to_dict and reports_to_json. Top level is a JSON array of violation objects with no wrapper and no summary count. Key order is register, bit, intended, actual, cycle, c_line. Violations keep input order. c_line is omitted when None, never written as null. Output uses indent 2 and no trailing newline. Wrong types raise TypeError (bool is rejected), out of range values raise ValueError. 12 new report tests added. Kiro reported 87 passed. All writes landed on the first try.
Choices made by Kiro, not defined by the design, the top level array with no wrapper, no summary count, input order, and the omitted c_line. Kiro read the JSON schema block of design.md (lines 259 to 287) in full, but I have not checked the exact match myself.
Verified by hand in Ubuntu, pytest 87 passed, cocotb TESTS=17 PASS=17, smoke TESTS=1 PASS=1, git status showed only report.py and test_engine_unit.py.
Not yet proven, the report has not seen violations from the real RTL. The UI spec depends on this format, so it must be final before the UI spec is written.
Credits used, about 3.58 for this run. Code commit d3fdb18.

## Task 8 part A, engine/demo.py ISR hero bug on real RTL (summary)
Prompt summary: create engine/demo.py with an async run_c_source(dut, source, seed) that parses a C snippet, replays the operations on the real RTL through BusDriver, reads pre and actual UART_ISR values, calls detect_violations and returns the reports plus JSON. Two ISR snippets (|= and direct assignment), tests/test_demo.py with 3 cocotb tests, test_demo added to the Makefile module list. Kiro was told not to run make or cocotb and only to run ast syntax checks.
Result: Kiro wrote demo.py, test_demo.py and changed one Makefile line. It made no pass claim, all expected values were derived by hand. Writes landed on the first try, sizes were not zero.
Choices made by Kiro, the seed drives only a background hw_set prefix that is followed by a reset, the replay itself has no seeded noise. The pre state 0b1001 is set with one hw_set pulse and bus.idle(1). Pre for a WRITE is a read before the write, actual is a read after each operation. A UART_RDR operation raises ValueError in part A.
Verified by hand in Ubuntu, pytest 87 passed, cocotb TESTS=20 PASS=20 (17 old plus 3 new), smoke TESTS=1 PASS=1, git status showed only Makefile, demo.py and test_demo.py. This proves on the real RTL that the |= snippet gives exactly one violation (UART_ISR bit 3, c_line 2, cycle 3) and the direct assignment gives an empty report.
Weak point, the seed has no effect on the replay, so the same seed test only shows that two runs without random noise are identical. It is not a strong determinism proof. To be decided before part 8B. The docstring of test_demo.py has odd wording (randomized-free) to fix later.
Not done yet, RDR double read replay, no LLM check, and the demo entry that prints the JSON. Task 8 is not complete.
Credits used, about 2.48 for this run. Code commit ec15868.

## Task 8 part 8B1: seeded replay in engine/demo.py (summary)
Prompt summary: rewrite run_c_source so the whole replay uses BusDriver with the seed, remove the old prefix that was followed by a reset, add optional trace dict, rewrite tests/test_demo.py (this is a summary, not the verbatim prompt).
Result: run_c_source(dut, source, seed, trace=None) now keeps the seeded hw_set noise active for the whole replay. seed None gives a quiet run. Kiro chose the timing rule, pre is read before the write, cycle is the commit edge, actual is read after the commit edge. tests/test_demo.py now has 7 cocotb tests.
Verified by hand: pytest 87 passed, cocotb TESTS=24 PASS=24, smoke TESTS=1 PASS=1, git status showed only engine/demo.py and tests/test_demo.py.
Review warnings: helper assumes first pre is 0b1001 for every seed (passed for seeds 7, 11, 13, 17, 19 only), pulse before noise is Kiro's hand reasoning, bit 1 noise is drawn but ignored by the RTL, _sampled_at needs a hw_log entry for cycle minus 1.
Known limit: when hardware sets bit 3 on the commit edge the detector reports nothing (about 1 seed in 8). Demo video must use the quiet run (seed None) and the write up must state this limit.
Credits used: about 4.91 (Kiro estimate).
Commit: 0efd7bb

## Task 8 part 8B2: RDR double read replay in engine/demo.py (summary)
Prompt summary: add RDR_DOUBLE_READ_SNIPPET and RDR_SINGLE_READ_SNIPPET and an async run_c_rdr_source that replays UART_RDR reads through BusDriver on the real RTL, builds (op, value, cycle) tuples and calls detect_rdr_double_reads, plus new cocotb tests in tests/test_demo.py (this is a summary, not the verbatim prompt).
Result: run_c_rdr_source(dut, source, seed=None, trace=None) returns (reports, json_text). Kiro chose rx_data 0xA5 driven with rx_valid high for one edge after reset, value taken before the commit edge, cycle is the commit edge. tests/test_demo.py now has 12 cocotb tests (7 old plus 5 new).
Verified by hand: pytest 87 passed, cocotb TESTS=29 PASS=29, smoke TESTS=1 PASS=1, git status showed only engine/demo.py and tests/test_demo.py. The double read gives bits 0, 2, 5, 7 with cycle 3 and c_line 3, the single read and two different handlers give an empty report, same seed gives identical JSON and hw_log, and five seeds (7, 11, 13, 17, 19) gave the same RDR reports.
Known gaps: grouping is by handler name, so two invocations of the same handler name would be one group and could give a false positive (no test yet). Only one rx_data value (0xA5) was tested. The seed independence is shown for five seeds only, not proven for all.
Credits used: about 4.82 (Kiro estimate).
Commit: 46d5a96

## Task 8 part 8B3: format_report, demo entry, determinism test, static no LLM check (summary)
Prompt summary: add format_report and a main() usage entry to engine/demo.py, add one three run determinism cocotb test to tests/test_demo.py, and add a new pure Python tests/test_no_llm.py that scans engine/ with ast (this is a summary, not the verbatim prompt).
Result: format_report(json_text) returns the text plus one final newline and raises TypeError for non strings. python3 -m engine.demo only prints a usage message, it does not run cocotb or iverilog. tests/test_demo.py now has 13 cocotb tests. tests/test_no_llm.py has 6 tests, 3 of them are negative or allow list tests for the scanner.
Differences from tasks.md (decided by me, Kiro followed my step and reported them): tasks.md wanted the determinism and no LLM checks in test_engine_unit.py (-k determinism, -k no_llm) and python -m engine.demo printing reports. I used a new file for no LLM, a seed None three run test in test_demo.py, and a usage message entry. This is an open decision for Task 10.
Verified by hand: pytest engine 87 passed, pytest no_llm 6 passed, cocotb TESTS=30 PASS=30, smoke TESTS=1 PASS=1, git status showed only engine/demo.py, tests/test_demo.py and the new tests/test_no_llm.py.
Not verified: python3 -m engine.demo has not been run by hand yet (cocotb import outside the simulator is unconfirmed).
Limits: the no LLM check is static. It finds forbidden imports from a closed list and direct eval or exec calls. It does not catch __import__, importlib, subprocess or SDKs outside the list, so it is not proof that no network is used at run time. Determinism was shown for seed None over three runs only.
Credits used: about 6.86 (Kiro estimate).
Commit: 8f234ca

## Task 9 part A, Hypothesis property tests 1 to 7

Prompt summary (this is a summary, not the verbatim prompt): asked Kiro to read design.md Properties 1 to 7 and the existing engine files, then write tests/test_engine_props.py with one Hypothesis test per property, without touching engine files, design.md, requirements.md, tasks.md or rtl/uart_ctrl.sv.

Result: 7 Hypothesis tests for Properties 1 to 7 in tests/test_engine_props.py. Kiro added derandomize=True on its own. Bit 1 follows Requirement 1.8 and the intended model. The actual value in the tests comes from a test side W1C model, not from the RTL.

Verified by hand in the Ubuntu terminal: pytest engine 87 passed, no_llm 6 passed, props 7 passed, cocotb 30 of 30, smoke 1 of 1, git status showed only the new file.

Known weak points: derandomize=True means the same 100 examples run every time. Properties 3, 4 and 5 check engine logic against a test side model, not against real hardware (only Property 8 will do that). The example count for all 7 tests is not confirmed. The design.md Property 2 wording conflicts with Requirement 1.8 and is still open.

Credits used: about 5.43
Commit: 5fc3110

## Design fix, Property 2 wording in design.md

Prompt summary (this is a summary, not the verbatim prompt): asked Kiro to read Requirement 1 (criteria 1.7 and 1.8), the Property 2 section of design.md and the Property 2 test in tests/test_engine_props.py, then fix only the Property 2 wording so it agrees with Requirement 1.8, changing as little as possible and touching no other file.

Result: Kiro changed one line in design.md. The W1C write effect formula now applies only to bits inside M of type W1C, and a new sentence says that a non W1C bit inside M keeps its pre value, with bit 1 (RX_READY, read only) as the example, per Requirement 1.8. design.md kept its existing UTF-8 BOM and LF line endings (no CRLF).

Verified by hand in the Ubuntu terminal: git status showed only design.md, git diff stat showed 1 insertion and 1 deletion, the diff with cat -A showed no CRLF, and the full new line was read on screen and ends with Requirement 1.8. No tests were run, because this was a text only change.

Known weak points: Kiro's claim that Requirement 1.7 is not relevant to Property 2 was not checked by me line by line. The new wording says "not W1C" in general, but only bit 1 of UART_ISR is a non W1C bit in the ISR mask case. How RDR (RTC) bits fit under Property 2 is not confirmed.

Credits used: about 5.4 (Kiro's own estimate)
Commit: 0c9fbbf

## Task 9 part B1, Property 8 RTL timing test

Prompt summary (this is a summary, not the verbatim prompt): asked Kiro to read design.md Property 8, Requirement 9, Task 9 and the bus driver, then write only tests/test_pbt_hw_timing.py. A cocotb test where Hypothesis draws a per cycle hw_set schedule, a write cycle and a target BIT, issues UART_ISR = (1U << BIT) on the real RTL, and fails with a neighbor wipeout message if another W1C bit goes from set to cleared. Kiro must not run make or cocotb, and must not touch the Makefile or engine files.

Result: one cocotb test. Kiro found that Hypothesis rejects async tests, so the @given test runs in a worker thread and sends each case over a queue to the cocotb side, which runs it on the RTL. W1C bits come from regmap bit_type, hw_set bit 1 is never driven, and the pre value is sampled at the falling edge before the commit. Kiro added suppress_health_check too_slow on its own. File is 6771 bytes, no BOM, no CRLF.

Verified by hand in the Ubuntu terminal: bit_type for UART_ISR gives W1C, RO, W1C, W1C. Running make with COCOTB_TEST_MODULES=test_pbt_hw_timing gave TESTS=1 PASS=1 FAIL=0, the test printed 100 examples ran and passed, and the run took about 3.6 seconds. git status showed only the new file. The Makefile module list is not updated yet (Task 9 part B2).

Known weak points: the test has no negative control, so it is not shown that it can catch a wipeout (an RMW style write should be tried against it). The printed count includes replays, so it does not prove 100 distinct examples. The shrinking path never ran because nothing failed. Schedule entries after the write are shifted one edge later. The pass shows only that this RTL did not wipe a neighbor on direct assignment in this run. It is randomized testing, not proof, and it does not check the RMW model used in Properties 3 to 5.

Credits used: about 6.95 (Kiro's own estimate)
Commit: 44237e6

## Task 9 part B2: add test_pbt_hw_timing to the uart_ctrl cocotb module list
- Prompt summary (summary, not verbatim): change exactly one line in tests/Makefile, the uart_ctrl COCOTB_TEST_MODULES line, to add test_pbt_hw_timing. No BOM, LF only, keep missing trailing newline, do not run make or cocotb, do not start Task 10.
- Result: Kiro changed only that line. Kiro reported size 510 to 529 bytes (19 bytes for ",test_pbt_hw_timing"), BOM False, CRLF False, no trailing newline kept.
- Verified by hand: git diff showed 1 file, 1 insertion, 1 deletion, only the module line changed. Full check in Ubuntu: pytest engine 87 passed, no_llm 6 passed, props 7 passed, cocotb TESTS=31 PASS=31 FAIL=0, pbt printed "100 examples ran and passed", smoke TESTS=1 PASS=1, git status showed only tests/Makefile modified.
- Not proven by this step: Property 8 has no negative control yet, so it is not shown that the test can catch a neighbor wipeout. The printed count includes Hypothesis replays.
- Credits used: 4.65 (Kiro estimate)
- Commit: 0453c76

## Task 9 parts C1 and C1b, negative control for Property 8
Prompt summary (a summary, not the verbatim prompt). C1 asked Kiro to create tests/test_pbt_negative_control.py, one cocotb test that runs the |= hero bug as an RMW on the real RTL (pre 0b1001, ISR |= bit 0) and checks that the wipeout condition reports bit 3. C1b asked for fixes, removing the meaningless final assert, asserting pre in every seeded case, and a comment that the wipeout function is a copy.
Result. C1 file created by Kiro (3910 bytes, ast check only, not run by Kiro). C1b rewrote it (6208 bytes, no BOM, no CRLF). Three of the seven checks I requested in C1b were wrong (post bit 0 always 0, post only 0b0000 or 0b1000, bit 0 check). Kiro refused them and instead asserted that post bit 0 and bit 3 equal the hw_set bits sampled at the commit edge from hw_log. Kiro also added a helper _run_hero_rmw that I did not ask for.
Verified by hand. Ran the test alone in the Ubuntu terminal, TESTS=1 PASS=1 FAIL=0. Quiet case pre=0b1001 post=0b0000 wiped=[3]. Seeds 7 and 17 gave post 0b1000 (hardware set wins, Requirement 1.7, now confirmed by the hw_log asserts), seeds 11, 13, 19 gave post 0b0000. Wipeout detected in 4 of 6 cases.
Not proven. This control shows only that the wipeout condition flags a known bad RMW result on the real RTL. It does not show that the real Property 8 pipeline (worker thread, queue, falling edge pre sample) fails on a bad write. The wipeout function is a copy and can drift from tests/test_pbt_hw_timing.py. Only 5 seeds were run, so the rate of missed reports is not confirmed. The test is not yet in the Makefile.
Credits. C1 5.14, C1b 5.13.
Commit. 8ed29b2 (pushed).

## Task 9 part C2, negative control added to the uart_ctrl cocotb module list
Prompt summary (a summary, not the verbatim prompt). Kiro was asked to change one line in tests/Makefile, adding test_pbt_negative_control at the end of the uart_ctrl COCOTB_TEST_MODULES line, with no BOM, LF, no trailing newline, size 529 to 555 bytes, and not to run make or cocotb. A first draft of this prompt had wrong byte numbers, I corrected it before sending, only the corrected prompt went to Kiro.
Result. Kiro changed only line 14, size 529 to 555 (26 bytes), no BOM, no CRLF, last byte unchanged. Kiro checked the old line matched once before writing.
Verified by hand. git diff showed 1 file, 1 insertion, 1 deletion, only line 14. Full check in the Ubuntu terminal, pytest 87, 6, 7 passed, cocotb TESTS=32 PASS=32 FAIL=0, pbt printed 100 examples ran and passed, negative control printed 4 of 6 detected, smoke 1 of 1. Recently changed files showed nothing unexpected.
Not proven. Property 8 real pipeline (worker thread, queue, falling edge pre sample) still has no negative control. The printed 100 examples includes Hypothesis replays.
Credits. C2 4.89.
Commit. 57800ac (pushed).

## Task 9 part D1, Property 8 pipeline moved into a function with a write method parameter
Prompt summary (a summary, not the verbatim prompt). Kiro was asked to refactor only tests/test_pbt_hw_timing.py with no behavior change. The pipeline (worker thread, queue, falling edge pre sample, post read) moves into run_wipeout_check(dut, bus, write_method). The real test passes direct_write. Same rule, same max_examples=100, no derandomize, _wiped_neighbours kept. No BOM, LF, Kiro not allowed to run make or cocotb.
Result. Kiro wrote the file, 7600 bytes, no BOM, no CRLF, python3 -m ast syntax check passed. Kiro also edited the module docstring, because the old line saying the Makefile does not list the module was out of date. Kiro raised a caveat for D2, bus.rmw reads first, so its commit comes two edges after the falling edge pre sample, and the pre value may differ from the old value that rmw returns.
Verified by hand. Full check in the Ubuntu terminal, pytest 87, 6, 7 passed, cocotb TESTS=32 PASS=32 FAIL=0, pbt printed 100 examples ran and passed, negative control printed 4 of 6 detected, smoke 1 of 1. git status showed only tests/test_pbt_hw_timing.py modified. I read the full git diff by hand, 38 insertions and 20 deletions, bus calls and their order unchanged.
Not proven. The pipeline has still never been shown to fail on a bad write, that is D2. The RMW pre value question is open, cause and effect not confirmed. The printed 100 examples includes Hypothesis replays.
Credits. D1 5.38.
Commit. a1ca0be (pushed).

## Task 9 part D2, negative control for the Property 8 pipeline with an RMW write
Prompt summary (a summary, not the verbatim prompt). Kiro was asked to create only tests/test_pbt_pipeline_negative_control.py. One cocotb test runs run_wipeout_check with an RMW write method (bus.rmw with SET, the |= hero bug) and expects an AssertionError containing "neighbor wipeout". Kiro was told to keep the pre sample at the falling edge before the write, to read the RTL to check that a set W1C bit only clears by a software write, and not to run make or cocotb.
Result. Kiro wrote the file, 2994 bytes, no BOM, no CRLF, python3 -m ast syntax check passed. Kiro reported from reading the RTL that W1C bits 0, 2 and 3 clear only by a bus write to UART_ISR or by reset, and that the rmw write commits two rising edges after the pre sample.
Verified by hand. I ran the file alone in the Ubuntu terminal with make COCOTB_TEST_MODULES=test_pbt_pipeline_negative_control, TESTS=1 PASS=1 FAIL=0. Output, neighbor wipeout schedule=[1, 0] BIT=2 write_at=1 commit_cycle=3 pre=0b0001 post=0b0000 cleared=[0], exception type AssertionError. I checked this counterexample by hand against the RTL logic. git status showed only the new untracked file.
Proven. The Property 8 pipeline (worker thread, queue, falling edge pre sample, post read) detects at least one bad RMW write, the Hypothesis shrinking path ran through the bridge, the sibling import works under cocotb.
Not proven. One run only, not repeated. The test is not in tests/Makefile yet, that is D3. The HypothesisSideeffectWarning messages in the output have a cause that is not confirmed. A negative control shows that the pipeline can fail, it does not show that the real test never fails wrongly.
Credits. D2 5.77.
Commit. 7370a94 (pushed).

## Task 9 part D3, add pipeline negative control to Makefile
Prompt summary (a summary, not the verbatim prompt). Add test_pbt_pipeline_negative_control at the end of the uart_ctrl COCOTB_TEST_MODULES line in tests/Makefile, nothing else, check the old line matches once, write without BOM and with LF, do not run make or cocotb.
Result. Kiro changed line 14 only. Size 555 to 590 bytes, no BOM, no CRLF, no trailing newline. Kiro's report wrote "line 555" for the old line match, which was a wrong wording for the byte size, harmless.
Verified by hand. git diff showed 1 insertion and 1 deletion in tests/Makefile only. wc gave 590 bytes, file says ASCII text. Full check passed, pytest 87, 6, 7 passed, cocotb TESTS=33 PASS=33, pbt 100 examples ran and passed, negative control detected in 4 of 6 cases, pipeline negative control line printed with AssertionError, smoke TESTS=1 PASS=1. git status and recently changed files showed only tests/Makefile.
Not proven. The suite ran once, the .hypothesis cache can replay old examples. The pipeline negative control shows the pipeline can fail, not that the real Property 8 test never fails wrongly. The cause of the HypothesisSideeffectWarning lines is not confirmed, the grep did not show them in this run.
Credits. 5.25.
Commit. 5b5852c.

## Task 9 part E, negative control imports the shared wipeout function
Prompt summary (a summary, not the verbatim prompt). Compare _wiped_neighbours in tests/test_pbt_hw_timing.py with the copy in tests/test_pbt_negative_control.py, and if equivalent replace the copy with a by name import, keep every printed line, assertion and value, do not run make or cocotb.
Result. Kiro reported the two functions equivalent and changed only tests/test_pbt_negative_control.py. The copied function, W1C_BITS and the bit_type import were removed, and the line from test_pbt_hw_timing import _wiped_neighbours was added. Size 6208 to 5841 bytes, no BOM, no CRLF, python3 -m ast passed. Kiro read design.md Property 8 only by grep, not by reading the section, which was against the prompt. No effect on this step, noted anyway.
Verified by hand. git diff showed 4 insertions and 12 deletions in that one file. The removed function body matched line 59 of test_pbt_hw_timing.py word for word. grep showed no W1C_BITS or bit_type left in the negative control. Full check passed, pytest 87, 6, 7 passed, cocotb TESTS=33 PASS=33, negative control output identical (quiet wiped [3], seeds 7 and 17 wiped [], detected in 4 of 6 cases), pipeline negative control line printed, smoke TESTS=1 PASS=1.
Not proven. One run only, the .hypothesis cache can replay old examples. The negative control was not broken on purpose after this change, so it is not shown that a wrong _wiped_neighbours would make it fail. Correction to the D3 entry. It said the grep did not show the HypothesisSideeffectWarning lines, but that grep does not filter for them, so this says nothing about whether they appeared. Their cause is still not confirmed.
Credits. 5.51.
Commit. d019328.

## Task 10 part A, tasks.md text fix (17 November 2026)
- Prompt summary (a summary, not verbatim): Kiro was asked to fix four stale or wrong passages in .kiro/specs/uart_core/tasks.md only (Task 8 determinism and no LLM placement, Task 8 Verify line, Task 9 Verify line, Task 10 module list and counts).
- Result: four passages changed, 4 insertions and 4 deletions, tasks.md is 13483 bytes, no BOM, no CR. Commit 2ef199c.
- Verified by hand: git diff stat shows only tasks.md. Both test names Kiro wrote exist (test_seed_determinism at tests/test_bus_driver.py line 118, test_demo_isr_rmw_three_quiet_runs_are_byte_identical at tests/test_demo.py line 331). Full check after the edit: pytest 87, 6, 7 passed, cocotb TESTS=33 PASS=33, smoke TESTS=1 PASS=1.
- Facts found by hand before this edit: pytest tests/ gives 100 passed and collects only test_engine_unit.py (87), test_no_llm.py (6), test_engine_props.py (7), no cocotb file. Kiro called this probably wrong without running it, the collect only run showed it is right. Example counts from Hypothesis statistics are 100, 100, 100, 64, 32, 100, 100 (Properties 4 and 5 ended with nothing left to do). The Task 8 filter -k "determinism or no_llm" on test_engine_unit.py selects nothing (exit code 5), so the old Task 8 Verify line failed when run literally.
- Not proven: the phrase "check the JSON reports" for test_demo.py in Task 8 line 61 is Kiro's wording and was not checked against the test code. The k filters regmap, parser, intended, detector, report overlap (13, 24, 14, 26, 31 selected, total 108 against 87 tests) and intended selects 14 tests, cause not confirmed. Kiro said it re read tasks.md, the read tool reused an earlier read, so a fresh read in this run is not confirmed.
- Credits: 5.74 estimated by Kiro.

## Task 10 part B1, demo runner python3 -m engine.demo run (18 November 2026)
- Prompt summary (a summary, not verbatim): Kiro was asked to add a runner so that python3 -m engine.demo run replays four demo snippets (ISR_RMW, ISR_DIRECT, RDR_DOUBLE_READ, RDR_SINGLE_READ) on the real RTL through cocotb and prints each name, C source and report. No argument had to keep the usage message and exit 0. The default make had to stay at 33 tests and tests/test_no_llm.py must not be weakened.
- Result: engine/demo.py changed (11999 bytes), tests/demo_print.py created (1739 bytes, not collected by pytest because its name does not start with test_). The runner calls make with COCOTB_TEST_MODULES=demo_print in tests, the cocotb module writes a temporary JSON file, the parent validates and prints it. tests/Makefile unchanged (590 bytes). Commit d725efe.
- Verified by hand: git diff showed the removed lines are only the old USAGE text, old main and its call, format_report lines were not removed. No argument prints the new usage and exits 0. pytest tests/ 100 passed, cocotb TESTS=33 PASS=33, smoke TESTS=1 PASS=1. python3 -m engine.demo run exits 0 and prints four blocks: ISR_RMW one violation (UART_ISR bit 3, intended 1, actual 0, cycle 3, c_line 2), ISR_DIRECT [], RDR_DOUBLE_READ bits 0, 2, 5, 7 (cycle 3, c_line 3), RDR_SINGLE_READ []. These match the Task 8 numbers. Negative control with a wrong cocotb module name made run_demo return 1 with "make exited with status 2" on stderr. git status stayed clean apart from the two files.
- Not proven: only one failure path was tested (make failure). Missing output file, wrong snippet order and a report that is not a JSON array have no negative control. The runner does not judge whether a report is right, it only checks for a JSON array, correctness comes from tests/test_demo.py. python3 -m engine.demo run has no automated test, only the hand run. Kiro read design.md only by grep again, against the prompt. It did not run the runner itself, as instructed.
- Credits: 5.29 estimated by Kiro.

## studio_ui requirements.md draft (18 November 2026)
- Prompt summary (a summary, not verbatim): Kiro (Spec agent) was asked to write only .kiro/specs/studio_ui/requirements.md in EARS notation for the Next.js studio with a FastAPI backend, a recorded snapshot fallback, a 32 bit register array, a violation list built from the report JSON, a reserved waveform region, error cases and wording rules. No design.md, no tasks.md, no other file.
- Result: requirements.md, 27812 bytes, no BOM, no CR, 10 requirements, 119 numbered criteria. Commit e47701e. Kiro read design.md, report.py and demo.py in full this time. demo_print.py and the Makefile came back as cached reads from earlier in its session. Kiro ran an automatic detailing pass (ten detailer calls and one merge) although the prompt said to stop after requirements.md, only requirements.md changed.
- Verified by hand: size, no BOM, CR count 0, git status showed only the studio_ui folder, web folder holds only .gitkeep.
- Known issue found by hand: Requirement 9 criterion 1 says Requirement 8 criteria 7 and 11, but after detailing the intended rules are criteria 10 and 14 (7 is the snapshot writer rule, 11 is the label rule). Committed as a draft, fix comes in a new commit.
- Not proven: the other 118 criteria were not checked line by line by me. Whether engine/c_parser.py rejects writes to RX_READY is not confirmed, the grep found no RX_READY text in c_parser.py. The Snapshot writer and a new engine entry point for user typed C do not exist yet, the requirements need them. Requirement 7 criterion 9 says the simulation was stopped after 70 seconds without a response, the Studio cannot know that, unconfirmed claim. The report carries only violation bits, so most register cells will show no violation reported, a design decision is still open. Parser error versus busy order is not defined, Kiro chose parser first.
- Credits: 5.06 estimated by Kiro.

## studio_ui requirements fix A (18 November 2026)
- Prompt summary (a summary, not verbatim): Kiro was asked to edit only .kiro/specs/studio_ui/requirements.md with two exact string edits. Requirement 9 criterion 1 had to point to Requirement 8 criteria 10 and 14, and Requirement 7 criterion 9 had to show a message that does not claim the simulation was stopped. It also had to check every other cross reference.
- Result: two lines changed, 2 insertions and 2 deletions, file 27834 bytes, no BOM, no CR. Commit 8b33328. Kiro read the whole file, edited directly with no subagent chain, 1.66 credits estimated by Kiro.
- Verified by hand: git status showed only this file, git diff showed exactly the two intended lines, size 27834, first bytes "# R", CR count 0.
- Not proven: Kiro's table of 16 cross references was not checked by me line by line, only the two changed lines. The other 118 criteria are not checked line by line. Requirement 7 criterion 9 and Requirement 9 criterion 6 now show two different messages for a missing response, which may confuse users, to be reviewed in the design step. Kiro's PowerShell output was cut off again and it verified the file with a separate command.

## studio_ui requirements part B (18 November 2026)
- Prompt summary (a summary, not verbatim): Kiro was asked to edit only .kiro/specs/studio_ui/requirements.md with two user decisions. First, a strict parser as a NEW entry point that calls the existing parse function and adds three extra checks (write to RX_READY, no handler, both registers), with the existing parse left unchanged. Second, a separate Replayed_State output (pre and post of the selected register) next to the unchanged report array, with the RDR post value measured from the RTL.
- Result: requirements.md changed from 27834 to 30770 bytes, no BOM, no CR, 10 requirements, Requirement 3 now has 25 criteria. Commit 96d19ea. Kiro read the whole file and engine/demo.py lines 30 to 110 and 126 to 190, edited directly with no subagent, 3.95 credits estimated by Kiro.
- Facts found by hand before the edit: the existing parse accepts a write to RX_READY (mask 2), a snippet with no handler, and a snippet that uses both UART_ISR and UART_RDR. It rejects a write to UART_RDR and an if statement. run_c_source records pre and actual only for WRITE and RMW. run_c_rdr_source records the value before each read and no value after it.
- Verified by hand: git status showed only this file, size 30770, first bytes "# R", CR count 0, 10 requirement headings, 25 criteria in Requirement 3, no old references to criteria 2 to 5, 2 to 6 or criterion 21 left, the new entry point lines are on disk.
- Not proven: Kiro's table of cross references was not checked by me line by line. The meaning of the new and rewritten criteria was not checked line by line. The new entry point name and signature were not checked against engine/c_parser.py. Known open issues committed on purpose: the Snapshot keeps report as an embedded array while the backend returns report as a string, the state for a snippet with only ISR reads is not defined, parser versus busy order is undefined, and Requirement 7 criterion 9 and Requirement 9 criterion 6 show different messages. Kiro's PowerShell output came back cut off again and it verified the file with separate byte checks.

## studio_ui requirements fix C (18 November 2026)
- Prompt summary (a summary, not verbatim): Kiro was asked to edit only .kiro/specs/studio_ui/requirements.md so that the Snapshot report value is stored as a JSON string, the same form as the report in a Backend response, and to add one criterion that the Studio uses the same reader for both. Nothing else was to be decided.
- Result: requirements.md changed from 30770 to 31410 bytes, no BOM, no CR, 10 requirements, Requirement 8 now has 16 criteria. Commit 873a787. Kiro read the whole file in two parts, edited directly with no subagent, 2.03 credits estimated by Kiro. Kiro caught and fixed its own missing blank line before the Requirement 9 heading.
- Verified by hand: git status showed only this file, size 31410, first bytes "# R", CR count 0, 10 headings, 16 criteria in Requirement 8, blank line before the Requirement 9 heading, the only reference to Requirement 8 criteria is now "criteria 11 and 15" in Requirement 9 criterion 1, the word embedded no longer appears and JSON string appears in the Glossary, Requirement 6 criterion 7 and Requirement 8 criterion 5.
- Not proven: the meaning of the new and rewritten criteria was not checked line by line. Requirement 8 criterion 16 says a report that cannot be read under criterion 6, but criterion 6 does not define the reader, only says to use the same one. Kiro's own byte check came back cut off in the shell, my hand check confirmed it. Still open on purpose: state for a snippet with only ISR reads, parser versus busy order, the two different no response messages (Requirement 7 criterion 9 and Requirement 9 criterion 6), and the new entry point name against engine/c_parser.py.

## studio_ui requirements fix D (18 November 2026)
- Prompt summary (a summary, not verbatim): Kiro was asked to edit only .kiro/specs/studio_ui/requirements.md with four decisions. First, a run request that fails the new entry point or the size check gets its own response even while a simulation is running, so parser error beats busy. Second, a snippet with only UART_ISR reads has a null Replayed_State and the Studio shows not replayed. Third, one common text for the no response case in Requirement 7 and Requirement 9. Fourth, Requirement 8 criterion 16 points to Requirement 9 criterion 4 as the reader rule.
- Result: requirements.md changed from 31410 to 32491 bytes, no BOM, no CR, 10 requirements, Requirement 7 now has 10 criteria. Commit 70d106b. Kiro read the whole file in two parts, edited directly with no subagent, 2.39 credits estimated by Kiro. Kiro caught and fixed its own missing blank line before the Requirement 8 heading.
- Verified by hand: git status showed only this file, size 32491, first bytes "# R", CR count 0, 10 headings, 10 criteria in Requirement 7, blank lines before the Requirement 8 and 9 headings, Requirement 9 criteria 11 and 12 now cite Requirement 7 criteria 7 and 9, the text No response arrived appears in Requirement 7 criterion 10 and Requirement 9 criterion 6, the old text stopped responding is gone.
- Not proven: the meaning of the new criteria was not checked line by line. Known open issue committed on purpose: Requirement 9 criterion 6 shows a message that says within 70 seconds, but its trigger (no response after the status check succeeded) has no 70 second limit. This came from my prompt, I asked for one common message without checking that the triggers differ. Requirement 8 criterion 6 still says the same reader without naming Requirement 9 criterion 4. The order of invalid_request (400) against busy is not defined. Kiro's cross reference table was not checked by me line by line.

## studio_ui requirements fix E (18 November 2026)

Prompt summary (summary only, not verbatim): Kiro was asked to remove the duplicate no response criterion (Requirement 9 criterion 6, same situation as Requirement 7 criterion 10 but without the 70 second limit) and to make Requirement 8 criterion 6 name Requirement 9 criterion 4 as the reader rule.

Result: requirements.md went from 32491 to 32242 bytes. Commit 70e2dd9 (9 insertions, 10 deletions). Kiro credits 2.11 (Kiro's own estimate).

Verified by hand: no BOM (first bytes "# R"), CR count 0, 10 requirement headings, Requirement 9 has 13 criteria numbered without a gap, blank line before every requirement heading, "No response arrived" appears only in Requirement 7 criterion 10.

Not proven: Kiro compared 9.6 and 7.10 before deleting and said only the "status check succeeded" condition is lost and it changes no outcome. That is Kiro's claim, I did not verify it. The meaning of the new wording and Kiro's cross reference table were not checked line by line. Cause of nothing else is confirmed.

## Handoff checks, Steps 57 to 60 (18 November 2026, no Kiro run, read only checks)

Summary: I checked git log and commit 2ef199c by hand against the handoff text. No Kiro prompt was used and no repo file other than this log was changed.

Findings by hand. First, the handoff said uart_core tasks.md was NOT changed in Task 10. That was wrong. Commit 2ef199c (Task 10 A) changed 4 lines in .kiro/specs/uart_core/tasks.md (Task 8, 9 and 10 verify text). The studio_ui commit chain is e47701e, 8b33328, 96d19ea, 873a787, 70d106b, 70e2dd9, each followed by its log commit. Second, the handoff said the example count of the 7 engine properties was not confirmed. I ran pytest tests/test_engine_props.py with --hypothesis-show-statistics. Result: Properties 1, 2, 3, 6, 7 ran 100 passing examples (stopped by max_examples=100), Property 4 ran 64 and Property 5 ran 32 (stopped because nothing left to do), 0 failing and 0 invalid everywhere, 7 passed. This matches the tasks.md text.

My own mistake: my first command in Step 59 used a grep pattern that did not match the statistics text, so it showed no counts. Step 60 fixed it.

Not proven: this shows how many examples ran, not that the properties check the right thing. Why Property 4 has exactly 64 cases was not checked against its strategy. Hypothesis is randomized testing, not proof. The content of the 4 changed tasks.md lines was read in the diff but not compared line by line with the current code. Cause of nothing else is confirmed.

## Parser entry point checks, Steps 62 to 64 (18 November 2026, no Kiro run, read only checks)

Summary: I checked engine/c_parser.py and studio_ui requirements.md by hand for the name and error shape of the parser. No Kiro prompt was used and no repo file other than this log was changed.

Findings by hand. engine/c_parser.py has one public parse function, parse(snippet), plus ParseError, SymbolError (a subclass of ParseError) and Operation. requirements.md never names the new strict entry point, it only says "the new entry point", so the name and signature must be decided in design.md. ParseError has the attributes line and message (docstring says 1 based line). A hand run of parse on two bad snippets gave SymbolError with line 1 for 'UART_ISR |= (1U << NOPE);' and line 2 when a blank line comes first, message "unknown bit 'NOPE' for UART_ISR". So the HTTP 422 body fields line and message can come from e.line and e.message.

My own mistake: in Step 62 I said I suspected ParseError might have no line number. It does have one. The doubt was wrong and I should have read the class before raising it.

Not proven: only one error type (unknown bit) was tried. Other error paths, errors on later lines of a longer snippet, and whether line can ever be 0 or None were not tested. Operation.c_line is int or None, so whether the requirement 15 line number always exists is not decided. Cause of nothing else is confirmed.

## 2026-11-19 - studio_ui requirements fix F (Step 68, commit 35c956f)

- **Prompt summary (summary, not verbatim):** Edit only `.kiro/specs/studio_ui/requirements.md` directly without a detailing pass or subagent chain, read the file in full first, update the busy exception criterion and the `Busy_State` glossary line to reflect the user's decision that `too_large` and `invalid_request` (HTTP 400) come before `parser_error` (HTTP 422) and before `busy` (HTTP 409), keep criterion numbers unchanged, check cross-references, preserve no BOM and LF endings, and verify on disk in PowerShell. (Note: the user ran the prompt drafted by Claude in the prior chat.)
- **Result:** `.kiro/specs/studio_ui/requirements.md` updated to 32497 bytes (up from 32242 bytes; 2 lines changed). Commit `35c956f` ("studio_ui requirements fix F: invalid and too_large before parser_error before busy (Kiro edit, checked by hand)"). Kiro reported Est. Credits Used: 3.97, elapsed 1m 41s.
- **Verified by hand (Step 69 and Step 70):**
  - `git status` and `git --no-pager diff --stat` confirmed only `.kiro/specs/studio_ui/requirements.md` changed (2 insertions, 2 deletions).
  - Byte check confirmed 32497 bytes, first 3 bytes `# R` (no BOM), CR count 0.
  - Structure script confirmed 10 requirement headings, blank line before every heading, and contiguous 1..N criterion numbering in all 10 requirements.
  - Confirmed by hand that busy criteria are Requirement 7 criteria 1 and 2, `invalid_request` is Requirement 6 criterion 5, and `too_large` is Requirement 3 criterion 25.
  - Diff confirmed changes only to the `Busy_State` glossary line and Requirement 7 criterion 2, matching the text of cited Requirement 3 criteria 21, 22, 25, Requirement 6 criterion 5, and Requirement 7 criterion 1.
  - Committed and pushed cleanly as `35c956f`.
- **Kiro choices not defined by instructions:**
  - Placed `too_large` before `invalid_request` when both could apply.
  - Scoped the explicit ordering only to the busy case (`WHILE a Simulation is running`), leaving the non-busy 400 vs 422 ordering unspecified in `requirements.md`.
  - Chose EARS wording `WHILE a Simulation is running, WHEN a run request arrives`.
- **Not proven:**
  - Whether Kiro actually read the full file on its own (only the final file bytes and diff were verified on disk).
  - Ordering of 400 and 422 checks when the Backend is not busy (to be settled in `design.md`).
  - Full audit of all remaining cross-references and criterion semantics across `requirements.md` (open item 18).
- **Mistakes named openly (Steps 66 to 68 and prior chat items 4 to 6):**
  - Prior chat mistake 4 (trivial): Claude said the fix E log commit message would be "docs: KIRO_LOG fix E" when it was actually "docs: KIRO_LOG fix E entry", and the log's final line "Cause of nothing else is confirmed" used awkward wording.
  - Prior chat mistake 5: Claude asked the busy ordering decision without a recommendation and in dense English, forcing the user to ask twice.
  - Prior chat mistake 6: Claude guessed "Requirement 10" for the busy criteria without reading its heading, and Claude's Step 68 prompt also wrongly cited Requirement 8 for `invalid_request` (actually Requirement 6 criterion 5) and `too_large` (actually Requirement 3 criterion 25). Step 69 proved the true locations.
- **Credits:** 3.97 Kiro credits (Kiro estimate).

## 2026-11-19 - studio_ui design draft and Steps 72 to 78 checks (Step 76, commit eb75f17)

- **Prompt summary (summary, not verbatim):** Create only `.kiro/specs/studio_ui/design.md` directly without a detailing pass or subagent chain, after reading 11 repo files in full. Define the strict parser entry point in `engine/c_parser.py` (leaving `parse` unchanged), `Replayed_State` with RTL-measured RDR post and a negative control, atomic Snapshot writer, local FastAPI Backend outside `engine/`, Next.js Studio with one shared reader, and full test strategy. Write UTF-8 without BOM and LF endings and verify on disk in PowerShell.
- **Result:** `.kiro/specs/studio_ui/design.md` created at 63051 bytes (911 lines, 14 H2 headings). Commit `eb75f17` ("studio_ui design draft (Kiro edit, checked by hand; open gaps O1-O5 and 4 review items)"). Kiro reported Est. Credits Used: 14.85, elapsed 36m 4s.
- **Verified by hand (Steps 72 to 78):**
  - Step 72: confirmed 10 headings in `requirements.md`, `broken=0` on single-criterion cross-references, and open item 17 exact location as Requirement 3 criterion 15.
  - Steps 73 and 74: read all 231 lines of `.kiro/specs/studio_ui/requirements.md` line by line (closing open item 18); confirmed range references (`R3.1`, `R3.7`, `R3.8`, `R3.10`, `R10.9`) and `UNPARSED` lines (`R3.24`, `R6.6`, `R6.10`, `R8.4`) had no broken references.
  - Step 75: confirmed `.kiro/specs/studio_ui/` contained only `requirements.md`. Confirmed in `engine/c_parser.py` (lines 230, 249, 251, 252) that `parse()` always sets `Operation.c_line` to a 1-based token line, never `None`. Probes confirmed `parse("")` and `parse("void h(void) {}")` both return `[]`, outside-handler statements get `handler=""`, and 3 error types (`bad_syntax_line3`, `bad_reg_line3`, `unterminated`) return 1-based `ParseError.line`.
  - Step 77: `git status` showed only `?? .kiro/specs/studio_ui/design.md`. Confirmed 63051 bytes, 911 lines, first 3 bytes `# D` (no BOM), final byte `0a` (LF), CR count 0, and 14 H2 headings. Probes proved existing `parse()` accepts `raw_int`, `raw_idx`, `compound_or`, `uint16`, and `plain_1`. Confirmed all 4 demo snippets match Kiro's `HANDLER_OPEN` and `FORM_*` rules. Confirmed `rtl/uart_ctrl.sv` lines 26-28 (`rdata` combinational without `re`) and line 47 (`rx_valid` wins over `rdr_read` on same edge). Confirmed only `tests/demo_print.py` references `demo_print` or `REGSPECTRE_DEMO_OUT`. Found `httpx` is not installed in `~/.venv` (`httpx_installed: False`), and `conftest.py` has no ignore rule.
  - Step 78: committed and pushed `.kiro/specs/studio_ui/design.md` cleanly as `eb75f17`.
- **Independent review (Claude):** Revised ceiling scores from 39/50 down to 37/50 (Impact 7, Implementation 8, Design 8, Innovation 6, Presentation 8) and accepted. Claude's earlier reply text (Proven, Not proven, mistakes, Fix A details) has not been pasted into this chat yet.
- **Not proven:**
  - Full line-by-line dump of all 911 lines of `design.md` from disk (only Kiro's write chunks plus disk size, line count, BOM, LF, and H2 headings were verified).
  - Whether Kiro's 6 cached files (`uart_core/design.md`, `demo.py`, `report.py`, `demo_print.py`, `tests/Makefile`, `test_no_llm.py`) matched disk completely in its session.
  - Derived cocotb `Replayed_State` values in Section 7.3 have not been run on real RTL.
  - Whether `pytest tests/` collects and fails on a new `tests/test_replayed_rtl.py`.
  - Design gaps and open items O1 to O5 remain open for Fix A.
- **Mistakes named openly:**
  - Kiro assumed RTL `rdata` and `rx_valid` behavior in Step 76 without reading `rtl/uart_ctrl.sv` in that turn (later verified by hand in Step 77).
  - Kiro left 4 review gaps in `design.md`: no JS line-counting rule matching Python `splitlines()`, missing non-`busy` 409 and non-`timeout` 504 rows in Section 6.5, `BOTH_REGISTERS` skipped when `parse()` fails on a later line, and listing `httpx` without checking `~/.venv`.
  - Gemini mistake 1: before Step 73, suggested rushing past open item 18 because of time.
  - Gemini mistake 2: Step 72 script regex missed range wording (`criteria 3 to 7`), fixed by reading the full file in Steps 73 and 74.
  - Gemini mistake 3: Step 76 expectation wrote 10 files when the Step 76 prompt listed 11 files.
  - Gemini mistake 4: carried forward the inflated 39/50 score without evidence until Claude's independent review lowered the ceiling to 37/50.
- **Credits:** 14.85 Kiro credits (Kiro estimate).
## studio_ui design.md Fix A & Fix B (Steps 80-87)

- **Measured facts (Step 80 & Step 84):** `pytest -q tests/` passed 100 tests in 1.29s (no `pytest.ini`/`pyproject.toml`/`setup.cfg`). Cold `make clean` + 4-snippet `python3 -m engine.demo run` took 1.85s (`exit=0`); warm run took 1.60s (`exit=0`). `httpx` is not yet installed in `~/.venv`.
- **Locked decisions (Step 81):**
  - **Replace:** Retire `tests/demo_print.py` and use `tests/snippet_run.py` as the single shared replay path for CLI and Backend (O3, O4).
  - **Separate:** Implement local `127.0.0.1` `studio_ui` first per Requirement 6; schedule Docker and public cloud deployment in a separate Deployment spec (D8).
- **Kiro Fix A (Step 82, 12.65 est. credits, 7m 28s):** Updated `.kiro/specs/studio_ui/design.md` only: shared 4-step `count_lines`/`countLines` rule (U+2028 = 1 line), HTTP 409/504 other-body `CANNOT_READ` mappings, `_scan_lines` `REG_NAME` check for `BOTH_REGISTERS`, fenced Python raw-string regex block (verified via `exec()` on 4/4 demo snippets and 4/4 negative cases), D8 + O1-O5 updates, `rtl/uart_ctrl.sv` citations (lines 26-28, 47), and `httpx` notes.
- **Kiro Fix B (Step 85, 5.57 est. credits, 2m 47s):** Updated `.kiro/specs/studio_ui/design.md` only after independent review: documented intentional `U+2028` divergence between `splitlines()` in `_scan_lines`/`c_parser.py:84` and `count_lines` (with Section 7.1 test case), added missing blank line before Section 5.4 Step 2, fixed `len(text.split("\n"))`, and updated O5 wording to "Mitigated on paper, pending Makefile change".
- **Disk & raw verification (Steps 86-87):** `design.md` is 949 lines, 70,643 bytes, UTF-8 no BOM, `CR=0`, trailing LF, 0 non-ASCII. Verified `FORM_ASSIGN`/`FORM_OR` on lines 129-130, `rtl/uart_ctrl.sv` lines 26-28 & 47, 0 `| |` double-pipe artifacts, and clean Section 7.1 table rows.
- **Process / Coach mistakes logged honestly:**
  1. Earlier labeled eyeball snippet matching and RTL reading as "proven" before running commands.
  2. Blamed Kiro for missing `httpx` in `~/.venv` and omitted `rtl/uart_ctrl.sv` from Step 76's read list.
  3. Phrased Step 81 decisions too technically, causing confusion over whether Decisions 1 and 2 were mutually exclusive.
  4. Omitted `--no-pager` on `git diff` in Step 83 (paused terminal in `less`).
  5. Sent summary instead of raw terminal output in the Step 83 review packet, called `len(...)`/U+2028 "no functional errors", and used a leading "ready to commit?" question.
## studio_ui tasks.md & Fix A (Steps 89-95)

- **Kiro initial creation (Step 89, 18.49 est. credits, 31m 56s):** Created `.kiro/specs/studio_ui/tasks.md` only (5 phases, 40 subtasks `1.1`-`5.12`, 40-wave JSON dependency graph, decision traceability D1-D8, design coverage table, and open items). Kiro caught a prompt path error (`tests/bus_driver.py` -> corrected to `engine/bus_driver.py` per Design 2.4) and declined to invent Tier 2/3 placeholders outside Design 6.14.
- **Independent review findings (Steps 90-93):** Raw terminal checks (`ids_match: True`, `no_duplicates: True`) uncovered a real sequencing/verification bug in Task 2.6 (`tests/demo_print.py` deletion and `NO_REFERENCES` grep ran before `engine/demo.py` was updated in Task 3.3), missing `.gitignore` handling for `tests/.sim.lock`, and missing rationale note on Task 1.6 (39/40 traceability).
- **Kiro Fix A (Step 94, 7.43 est. credits, 11m 28s):** Updated `.kiro/specs/studio_ui/tasks.md` only: moved `tests/demo_print.py` deletion + `NO_REFERENCES` grep (and removal of all 3 `engine/demo.py` references at lines 207, 211, 244) to Task 3.3; added `python3 -m engine.demo run` regression checks to Tasks 2.5 and 2.6; added `.gitignore` (`tests/.sim.lock`) + `git check-ignore -v` to Task 3.2; added intentional-omission traceability note to Task 1.6; fixed 3 mismatched Requirement citations (Tasks 2.8, 3.3, 5.7); `validate_spec_format` raw output: `No format issues found.`
- **Raw verification (Step 95):** `git status --short` showed only `?? .kiro/specs/studio_ui/tasks.md` (1,101 lines, 61,259 bytes, UTF-8 no BOM, `CR=0`, trailing LF, 0 non-ASCII). Verified `demo_print`, `broken`, `engine.demo run`, `sim.lock`, and Task 1.6 note hits against reviewer commit rules.
- **Log correction (for earlier Step 77 entry at line 355):** Line 355 previously stated "only `tests/demo_print.py` references `demo_print` or `REGSPECTRE_DEMO_OUT`." That was inaccurate for `demo_print`: `engine/demo.py` also references `demo_print` at lines 207, 211 (`DEMO_COCOTB_MODULE = "demo_print"`), and 244. Corrected here and tracked in Task 3.3.
## studio_ui Phase 1: Strict Parser (Steps 97-100)

- **Kiro implementation (Step 97, 7.67 est. credits):** Completed Tasks 1.1-1.6 across `engine/c_parser.py` (additive: 8 message constants, Design 1.3 regex block, `_safe_line`, `_strip_comments`, `_scan_lines`, `_reject_message`, `parse_user_snippet`; existing `parse()` and `_tokenize()` unchanged, 1 diff deletion was trailing LF only) and `tests/test_strict_parser.py` (36 unit tests + 4 Hypothesis property tests, 4 demo literals copied without importing `engine.demo`). Updated Phase 1 checkboxes in `.kiro/specs/studio_ui/tasks.md`.
- **Verification & independent review (Steps 98-99):** `pytest -q tests/test_strict_parser.py` passed (`40 passed in 2.31s`), Phase 1 regression gate passed (`100 passed in 1.08s`), full `pytest -q tests/` passed (`140 passed in 1.78s`). In-memory mutation check confirmed `REG_NAME` disablement breaks `BOTH_REGISTERS` tests. Excluded Kiro's untracked `.kiro/specs/studio_ui/tasks.meta.json` from commit.
## studio_ui Phase 2: Replay Path & Real-RTL Tests (Steps 101-103)

- **Kiro implementation (Step 101, 9.66 est. credits):** Completed Tasks 2.1-2.8 across `engine/snippets.py` (new, D7 no-cocotb), `engine/replayed_state.py` (new, D7 no-cocotb), `tests/test_replayed_state.py` (new, 18 unit tests), `engine/bus_driver.py` (`BusDriver.peek` added, 0 code deletions), `engine/demo.py` (`run_c_source` accesses + `replayed_state`; `run_c_rdr_source` `post_probe`, `rx_on_read`, `replayed_state`), `tests/snippet_run.py` (new shared cocotb replay module; `tests/demo_print.py` retained until Task 3.3), `tests/test_replayed_rtl.py` (new, 7 cocotb tests enforcing O5 guardrail), and `tests/Makefile` (1-line append `,test_replayed_rtl`).
- **Verification & independent review (Steps 102-103):** `pytest -q tests/test_replayed_state.py` passed (`18 passed`), O5 guardrail confirmed (`158` collected, `0` from `test_replayed_rtl.py`), full `pytest -q tests/` passed (`158 passed`), `make COCOTB_TEST_MODULES=test_demo` passed (`13/13`), full `make` passed (`40/40`, confirming all 7 derived `Replayed_State` values and negative control on real RTL), `python3 -m engine.demo run` passed (`DEMO_RUN_OK`), and `engine/snippets.py` literals matched `tests/test_strict_parser.py`. Marked Tasks `2.`, `2.9`, `2.10` complete and added `.kiro/specs/*/tasks.meta.json` to `.gitignore`.
## studio_ui Phase 3: Snapshot Writer, Sim Runner & Demo CLI (Steps 104-106)

- **Kiro implementation (Step 104, 7.35 est. credits, 20m 46s):** Completed Tasks 3.1-3.3 across `engine/snapshot.py` (new, D7 no-cocotb), `tests/test_snapshot.py` (new, 16 test functions), `engine/sim_runner.py` (new, D7 no-cocotb, `flock` + `start_new_session=True` + temp files + SIGTERM/SIGKILL), `tests/test_sim_runner.py` (new, 9 test functions), `.gitignore` (`tests/.sim.lock`, Design C18), and `engine/demo.py` (updated `run_demo()` to use `run_replays` + `write_snapshot_atomic`, removed all 3 `demo_print` references); deleted `tests/demo_print.py`.
- **Verification & independent review (Steps 105-106):** Cleared stale caches and confirmed `tests/demo_print.py` `DELETED` with `NO_REFERENCES`; `git check-ignore -v tests/.sim.lock` matched `.gitignore:8`; D7 no-cocotb confirmed; `pytest -q tests/test_snapshot.py tests/test_sim_runner.py` passed (`38 passed`), full `pytest -q tests/` passed (`196 passed`); Task 3.4 `python3 -m engine.demo run` generated `web/public/demo_snapshot.json` (1,829 bytes, all 4 records and real-RTL `replayed_state` values); Task 3.5 full `make` passed (`40/40`) with identical snapshot SHA-256 before and after. Marked Tasks `3.`, `3.4`, `3.5` complete and committed snapshot.
## studio_ui Phase 4: Local FastAPI Backend (Steps 107-111)

- **Kiro implementation (Step 107, 7.32 est. credits; Step 109 1-line fix, 2.38 est. credits):** Completed Tasks 4.1-4.6 across `backend/__init__.py`, `backend/requirements.txt` (`fastapi`, `uvicorn`, `httpx`), `backend/validation.py` (pure Python `count_lines`, `RunRequest`, `ErrorReply`, `validate_run_request` with `too_large -> invalid_request -> parser_error` order), `backend/app.py` (local-only CORS, `GET /api/status`, `GET /api/snippets`, `POST /api/run` with `threading.Lock` 409, `run_in_threadpool` 60s timeout 504, `SimulationFailed` 500, no `0.0.0.0`, no snapshot writes), `tests/test_count_lines.py` (11 tests), `tests/test_backend_api.py` (20 tests), and `tests/test_backend_no_llm.py` (5 tests). Fixed 1-line `demo_snapshot.json` literal leak in `tests/test_backend_api.py` caught by Phase 3's `test_snapshot.py` guard.
- **Verification & independent review (Steps 108b, 110-111):** Installed backend deps (`fastapi 0.163.0`, `uvicorn 0.54.0`, `httpx 0.28.1`), passed `pytest -q tests/` (`254 passed, 0 failed`), and passed Task 4.7 live `uvicorn` smoke test on `127.0.0.1:8000` (real RTL `ISR_RMW_SNIPPET` 200, unchanged `demo_snapshot.json` SHA-256, plus live 400/422 error checks). Marked Tasks `4.` and `4.7` complete and corrected the `design.md` 5.5 `[checked.as_run()]` typo.
## studio_ui Phase 5 Part A: Next.js Scaffold & Pure TS Lib Modules (Steps 112-113b)

- **Kiro implementation (Step 112, 10.03 + 5.55 + 0.88 = 16.46 est. credits across resume):** Completed Tasks 5.1-5.5 across `web/package.json`, `web/tsconfig.json`, `web/next.config.mjs`, `web/vitest.config.ts`, `web/app/layout.tsx`, `web/app/page.tsx`, `web/lib/config.ts`, `web/lib/types.ts`, `web/lib/messages.ts` (28 constants + verbatim Requirement 10 disclaimers/replayed notes), `web/lib/reader.ts`, `web/lib/snippetState.ts`, `web/lib/registerCells.ts`, and Vitest suites `web/__tests__/reader.test.ts` (39 tests), `web/__tests__/snippetState.test.ts` (27 tests), and `web/__tests__/registerCells.test.ts` (15 tests). Left `web/public/demo_snapshot.json` untouched (1,829 bytes).
- **Verification & independent review (Steps 113-113b):** Ran `npm install` (Node v22.22.1, npm 9.2.0, 173 packages), `npm test` (`3 test files, 81 passed`), full `pytest -q tests/` (`254 passed, 0 failed`), and confirmed `web/public/demo_snapshot.json` SHA-256 unchanged (`d3e95e8c...3f8943`). Committed checkpoint with `web/package-lock.json`, ran `npm audit --omit=dev`, and type-checked Part A with `npx tsc --noEmit --incremental false` using a temporary `StudioPage.tsx` stub.
## studio_ui Phase 5 Part B: Studio UI, Poller, Component Tests & Static Check (Steps 114-120)

- **Kiro implementation (Steps 114, 116, 118; 14.38 + 3.51 + 0.99 = 18.88 est. credits):** Completed Tasks 5.6-5.11 across `web/lib/runState.ts`, `web/lib/api.ts`, `web/lib/poller.ts`, `web/lib/sources.ts`, 8 UI components under `web/components/`, `web/app/StudioPage.tsx`, Vitest suites (`runState.test.ts`, `poller.test.ts`, `disclaimers.test.tsx`, `recordedText.test.tsx`, `violationList.test.tsx`), `tests/test_web_static.py`, `.gitignore` (`web/.next/`, `web/next-env.d.ts`, `*.tsbuildinfo`), and updated `tests/test_snapshot.py` to allow only `engine/snapshot.py` (sole writer) and `web/lib/api.ts` (sole read-only fetcher). Fixed `poller.ts` zero-delay branch so immediate next polls do not clamp to 1ms under fake timers.
- **Verification & independent review (Steps 115, 119-120):** Verified `npx tsc --noEmit` (`exit 0`), `npm test` (`8 test files, 152 passed`), `npm run build` (clean, Next.js added `esModuleInterop: true` in `web/tsconfig.json`), full `pytest -q tests/` (`261 passed, 0 failed`), and `web/public/demo_snapshot.json` SHA-256 unchanged (`d3e95e8c...3f8943`). Task 5.12 and parent Task 5 remain open pending manual browser verification; R1.2 waveform row sizing deferred pending wording check.

---

### Phase 5 Final Sign-Off — R1.2 Waveform Fix & Task 5.12 Browser Check (Steps 121–125)

*Supersedes the previous entry's pending status for R1.2, Task 5.12, and parent Task 5.*

- **Step 121 (Kiro, 3.68 est. credits):** Updated `web/app/StudioPage.tsx` (4 lines) to satisfy Requirement 1.2 (fixed `Waveform_Placeholder` position and size): locked `mainStyle` to `height: "100vh"`, `boxSizing: "border-box"`, `overflow: "hidden"`, `gridTemplateRows: auto minmax(0, 1fr) 200px`, and added `minHeight: 0, overflow: "auto"` to `codeStyle` and `resultsStyle`.
- **Step 122 (WSL verification):** `npx tsc --noEmit` exit `0`, Vitest `8` files / `152` passed, `npm run build` clean, `pytest -q tests/` `261` passed, `web/public/demo_snapshot.json` SHA-256 unchanged (`d3e95e8c4020350bf9e0cf4ffb0a2ddf67a16c922473b385cf80deaa6c3f8943`).
- **Step 123 (Task 5.12 manual browser check in Chrome on `http://127.0.0.1:3000`):** Verified initial load (4 demo names, `ISR_RMW_SNIPPET`, 5 disclaimers, fixed waveform text, `UART_ISR` 32 cells), live run (`Live result`, `UART_ISR` bit 3 violation, 2 replayed notes, waveform fixed while results scrolled), register switch (`UART_RDR` updated without re-run), user snippet error (`for (;;) {}` -> `Line 1: loops are not supported ('for')`), offline recorded fallback (`Recorded output, created 2026-11-20T09:14:17Z`, no word `"live"`), and offline user snippet rejection (`The backend is unreachable. User snippets need the backend.`). Servers stopped cleanly and snapshot SHA-256 verified unchanged.
- **Step 124 (Kiro, 3.95 est. credits):** Updated `.kiro/specs/studio_ui/tasks.md` to mark Task `5.12` and parent Task `5.` as `[x]` (zero unchecked tasks remaining).
- **Known accepted risk (`npm audit --omit=dev`):** Reports 2 vulnerabilities across `postcss` (high, 4 advisories) and `next` (moderate, `15.5.29` in `web/package-lock.json`). `npm audit fix --force` is intentionally not run because it upgrades to `next@16.4.6` (breaking change to the tested Phase 5 build). Studio only builds local CSS; upgrading Next.js is deferred to post-hackathon maintenance.
- **Correction note (line 355):** The earlier claim that only `tests/demo_print.py` referenced `demo_print` was inaccurate; `engine/demo.py` also referenced it.

---

### Tier 1 Audit Closure — `BusDriver.peek` D5 Test & Real-Server `409` Proof (Steps 134–148)

- **Step 134 (Kiro, 4.62 est. credits):** Added `test_peek_does_not_clear_rdr` to `tests/test_bus_driver.py`. It is a cocotb test, so the O5 guardrail holds. It checks that `peek()` leaves `re` at 0 and does not clear `UART_RDR` across a rising edge. Commit `6af384b`. The only deleted line in that diff is the previous last line of the file, which gained a trailing newline.
- **Step 135 (WSL verification):** Confirmed that `engine/demo.py:200` calls `bus.peek(RDR_ADDR)`, inside the `lambda` that is the default post probe of `run_c_rdr_source`. The `re.value = 0` to `1` mutation in `engine/bus_driver.py` was a temporary hand edit in the shell, reverted immediately via `git checkout` and never committed. With it applied, `test_peek_does_not_clear_rdr` failed on its `re == 0` assertion, `AssertionError: peek must not assert the read strobe, re=1`, with 6 of 7 tests in `tests/test_bus_driver.py` passing. This proves protection of the read strobe only. The later check that `UART_RDR` survives a rising edge, and the `we.value` path, were not mutated separately. Reverting the mutation restored 7/7 passing, and `pytest` gave 261/261.
- **Real-server `409` lock check (Step 135):** A real `uvicorn` server returned `409 busy` while a run held the lock, and the lock was released afterwards: `AFTER_BUSY_REQ3=HTTP=200` in all 3 trials.
- **`npm audit --omit=dev` (Step 135):** Reported `2 vulnerabilities (1 moderate, 1 high)`, covering 4 PostCSS advisories reached through `next`, and 0 critical. The high-severity `postcss` advisory remains open in production dependencies. It is an accepted post-hackathon risk. `npm audit fix --force` would upgrade to `next@16.4.6`, a breaking change to the tested Phase 5 build, so it was not run.
- **Step 137 (Kiro, 4.81 est. credits):** Rewrote the Tier 1 Audit Closure section above to correct its claims (commit `5ddb7a9`).
- **Step 141 (Kiro, 4.36 est. credits):** Committed three accuracy fixes in `1c35f44`: the `npm audit --omit=dev` wording now reads across `postcss` (high, 4 advisories) and `next` (moderate), with `next` `15.5.29` cited from `web/package-lock.json`; the Step 135 entry now records that the `re.value = 0` to `1` mutation was a temporary hand edit in the shell, reverted via `git checkout` and never committed; and the Step 137 bullet was added.
- **Step 144 (Kiro, 4.29 est. credits):** Fixed post-run `SnippetSelector` and `RunControl` clipping in `web/app/StudioPage.tsx` (capped `headerStyle` at `30vh` and made `codeStyle` a flex column) and updated `docs/KIRO_LOG.md` (commit `f42ecb7`).
- **Step 146 (Kiro, 4.16 est. credits):** Updated `web/components/CodePane.tsx` to a flex column with `minHeight: 120` on the `<textarea>` so the code pane fills available height without clipping controls.

---
### Tier 2 Milestone 1: SystemRDL Register Map
- **Step:** Step 147+ (Kiro)
- **Scope:** Moved the UART register schema from hand-written Python into a SystemRDL source. `engine/rdl_parser.py` is a stdlib-only parser that builds the schema, and `engine/regmap.py` loads it and keeps the same names and `REGISTERS` shape.
- **Files:** `rtl/uart_ctrl.rdl` (created), `engine/rdl_parser.py` (created), `engine/regmap.py` (updated), `tests/test_rdl_parser.py` (created), `.gitignore` (`.coverage` added).
- **Tests:** Parser, regmap, and malformed-input tests, including targeted tests for the three partial branches in `engine/rdl_parser.py`. The `systemrdl-compiler` cross-check covers addresses and `(bit_name, access)` pairs for synthetic `RW` and `WO` fields. `RSVD` is verified by `test_sw_na_field_is_rsvd` and `test_reserved_instance_without_sw_is_rsvd` because `systemrdl-compiler` rejects `sw = na;` during elaboration.
- **Verification:** `pytest -rs tests/` -> `330 passed, 0 failed, 0 skipped` (with `systemrdl-compiler 1.33.0` active in `.venv`); `make -C tests` (Icarus Verilog 12.0 + cocotb 2.1.0) -> `41/41` passed; `100%` line and branch coverage on `engine/rdl_parser.py` (124/124 branches) and `engine/regmap.py` (8/8 branches). Both `systemrdl-compiler` cross-checks pass (`UART_ISR`, `UART_RDR`, and synthetic `RW`, `WO`). `RSVD` is verified by parser unit tests because `systemrdl-compiler 1.33.0` rejects `sw = na;` during elaboration even with `hw` set.
- **Scope & limitations:** End-to-end RTL-to-RDL verification in Milestone 1 covers Bit 3 `OVERRUN_ERR` (W1C, killed via `test_demo` and `test_pbt_negative_control`) and `UART_RDR` `onread = rclr` (killed via the `test_demo` RDR tests), not `test_replayed_rtl.py`. Removing `onwrite = woclr;` from Bit 0 `TX_DONE` fails 3 `test_engine_unit` intended-model tests plus golden/definition tests, not detector tests. Bit 1 `RX_READY` is flagged only by golden/definition tests when changed from `sw = r;` to `sw = rw;`. Removing `onwrite = woclr;` from Bit 0 or Bit 2 `PARITY_ERR`, or changing Bit 1 to `sw = rw;`, still leaves `make -C tests` at 41/41. When `onwrite = woclr;` is removed from Bit 3 `OVERRUN_ERR` in a temporary copy, the 9 other pytest test files (168 tests, outside the 3 parser, unit, and no-LLM files) all pass. That Bit 3 mutant survives those 168 tests and is caught by the detector, demo, and PBT tests. No separate Tier 2 spec file exists in `.kiro/specs/`. The root `KIRO_LOG.md` holds the standalone `Tier 2 UI/UX Overhaul & Browser Polish` entry and stays untouched for now. Moving or linking it is deferred to a later log cleanup step.

### Tier 2 Milestone 1: cocotb RDL-to-RTL link for UART_ISR bits 0, 1, 2
- **Scope:** `tests/test_rdl_isr_link.py` (new) drives `UART_ISR` through the cocotb bus driver. Bits 0 `TX_DONE` and 2 `PARITY_ERR` must clear on write 1. Bit 1 `RX_READY` must stay set on write 1. Bits 0 to 3 must keep their values when a neighbor is written. The expected behavior for the written bit comes from `engine/regmap.py`, which is built from `rtl/uart_ctrl.rdl`. The module is added to `COCOTB_TEST_MODULES` in `tests/Makefile`.
- **Schema guard mutants (`rtl/uart_ctrl.rdl`, not RTL):** Three single-bit RDL mutants were run in temp copies, and the committed RDL was not changed. Each fails only the test for its own bit, and each failure is the access guard, `UART_ISR bit N is RW in the RDL, but this test models only W1C and RO`. Bit 0 `TX_DONE` without `onwrite = woclr;` fails `test_isr_bit0_tx_done_w1c`. Bit 1 `RX_READY` changed from `sw = r;` to `sw = rw;` fails `test_isr_bit1_rx_ready_ro`. Bit 2 `PARITY_ERR` without `onwrite = woclr;` fails `test_isr_bit2_parity_err_w1c`. These show that the RDL and the test model disagree. They do not show an RTL defect.
- **RTL behavior mutants (`rtl/uart_ctrl.sv`, RDL unmodified):** The committed RTL was not changed. Each mutant changes one constant in `clear_mask` in a temp copy. Each fails only its expected test, with a value mismatch from the bus read:
  - Mutant A, mask `4'b1101` to `4'b1100` (bit 0 no longer W1C): `test_isr_bit0_tx_done_w1c` fails with `write 1 to ISR bit 0: expected ISR 0b1110 from the RDL model, got 0b1111 (before 0b1111)`.
  - Mutant B, mask `4'b1101` to `4'b1001` (bit 2 no longer W1C): `test_isr_bit2_parity_err_w1c` fails with `write 1 to ISR bit 2: expected ISR 0b1011 from the RDL model, got 0b1111 (before 0b1111)`.
  - Mutant C, mask `4'b1101` to `4'b1111` (bit 1 clearable by write): `test_isr_bit1_rx_ready_ro` fails with `write 1 to ISR bit 1: expected ISR 0b1111 from the RDL model, got 0b1101 (before 0b1111)`.
- **Harness:** `tests/mutate_isr.py` copies the repo to a temp directory, applies one change to the copy, and runs only `test_rdl_isr_link`. The unmodified copy passes 3/3. Each schema guard and RTL behavior mutant fails its expected test.
- **Verification:** `make COCOTB_TEST_MODULES=test_rdl_isr_link` passes 3/3 on the unmodified RDL and RTL. `make -C tests` passes 44/44 (Icarus Verilog 12.0, cocotb 2.1.0). `python tests/mutate_isr.py` prints `ALL CHECKS AS EXPECTED`.
- **Limitation:** The schema guard mutants are caught only by the access guard. Bus behavior is checked for the bits with W1C and RO access. The RTL behavior mutants cover one `clear_mask` constant per bit. Other RTL defects, such as an RW bit that stores the written value, are not covered by these tests.

### Tier 2 Milestone 1 completion: missing unlock and missing volatile
- **Scope:** The four bug classes now run through the demo path. `rtl/uart_ctrl.rdl` and `rtl/uart_ctrl.sv` add `UART_LOCK` (0x0C, `UNLOCKED` read-only) and `UART_CTRL` (0x10, `ENABLE` RW). A write of 0xA5 to `UART_LOCK` opens a window for the next bus write, and any other bus write closes it. `engine/regmap.py` adds `UNLOCK_KEY`, `PROTECTED_REGISTERS`, and the two register addresses. `engine/c_parser.py` accepts peripheral pointer aliases and the `UART_LOCK` plus `UART_CTRL` pair. Aliases take `uint8_t` or `uint32_t`, with `volatile` optional, and they can point only to `UART_ISR`, `UART_LOCK` or `UART_CTRL`. `engine/intended_model.py` adds `lock_window_before`, `reused_reads`, and the RW rule. `engine/detector.py` adds `detect_lock_violations` and `detect_stale_reads`. `engine/demo.py` adds `run_c_multi_source`, and `tests/snippet_run.py` routes to it.
- **Snippets:** `LOCK_MISSING_UNLOCK_SNIPPET` (bug) and `LOCK_UNLOCK_SNIPPET` (control). `VOLATILE_STALE_READ_SNIPPET` (bug) and `VOLATILE_READ_SNIPPET` (control). The demo set is now eight snippets. The web wiring is `web/lib/reader.ts` (`DEMO_NAMES`, and `UART_CTRL` as a report register), `web/components/ExampleCards.tsx`, `web/components/BugReportCards.tsx`, and `web/app/overview/page.tsx`. `StudioPage` takes its selector list from `DEMO_NAMES`, so it needed no change.
- **Semantics:** A lock violation is a `UART_CTRL` write made with the window closed, where the intended bit is 1 and the RTL result is 0. A stale-read violation is a non-volatile alias read that repeats an earlier read of the same register in the same handler, with no write between them. The replay uses the reused value and takes a fresh value with `peek`, which has no side effects. A `PARITY_ERR` pulse is driven after the first read. Each bit that differs is reported with `intended` = fresh bit and `actual` = reused bit. The report format is unchanged.
- **Snapshot:** `web/public/demo_snapshot.json` was regenerated with `python3 -m engine.demo run`. It has eight records, and the four Tier 1 records keep their earlier reports. SHA-256 is `ac9bf96d910ce0d54eb4be9cc637695ba602d0cbdc21bb546ea4fb299e0a9a00`.
- **Verification:** `python -m pytest -q tests/` passes 364 tests with 0 skipped, including the systemrdl cross-checks. `make -C tests` passes 54/54 (Icarus Verilog 12.0, cocotb 2.1.0). `npx tsc --noEmit` is clean, and `npm test` passes 152/152. `python tests/mutate_isr.py` prints `ALL CHECKS AS EXPECTED`, which covers the baseline and the six ISR mutants.
- **Limits:**
  - The lock check reports only lost writes. A broken RTL that accepted a write with the window closed would show intended 1 and actual 1, which the check does not report.
  - The stale-read check relies on a model of compiler reuse. It covers only reuse of one register within one handler. A single non-volatile read has no visible symptom.
  - Pointer aliases to `UART_RDR` are not supported.
  - The four new snippets have a null replayed state, so no replayed-state note is shown for them.
  - No mutation harness exists yet for the lock or volatile classes.

### Write-only (WO) and reserved (RSVD) bit misuse
- **Scope:** Two checks only. A read of a WO bit that differs from what the firmware last wrote. A write of 1 to a reserved bit that reads back as 1. SystemRDL import wiring and DMA/watchdog are not part of this step.
- **Schema:** `rtl/uart_ctrl.rdl` and `rtl/uart_ctrl.sv` add `UART_CMD` at 0x14. Bit 0 `FLUSH` is `sw = w` (WO) and reads 0. Bits 7:1 are `reserved[7:1]` with no `sw`, which RegSpectre reads as RSVD. `engine/regmap.py` adds `CMD_ADDR`.
- **Design choice:** The RTL stores what software writes to reserved bits, so a 1 written there reads back as 1. Intended value of a reserved bit is 0. If an RTL masks reserved writes, the replay reports nothing for them. Confirm this choice before relying on the RSVD check.
- **Parser and model:** `engine/c_parser.py` accepts `UART_CMD = (1U << FLUSH);`, `UART_CMD = (1U << BIT);` with BIT 0..7, `UART_CMD = 0U;`, and reads as declarations. It rejects bits above 7 and RMW forms. `engine/intended_model.py` gives WO bits the written value, RSVD bits 0, and adds `written_value`. `engine/detector.py` adds `detect_wo_reads` and `detect_rsvd_writes`.
- **Runner:** `engine/demo.py` `run_c_multi_source` tracks the firmware's belief of UART_CMD. Reads are compared with that belief. Writes are checked with the bus value. `tests/snippet_run.py` routes any snippet that names a register other than UART_ISR to this runner.
- **Snippets:** `WO_READ_BACK_SNIPPET` (bug) and `WO_WRITE_ONLY_SNIPPET` (control). `RSVD_WRITE_ONE_SNIPPET` (bug) and `RSVD_WRITE_ZERO_SNIPPET` (control). The demo set is now 12 snippets. Wired into `web/lib/reader.ts` (`DEMO_NAMES`, `UART_CMD` as a report register, width 8), `web/components/ExampleCards.tsx`, `web/components/BugReportCards.tsx`, and `web/app/overview/page.tsx`.
- **Systemrdl cross-check:** `systemrdl-compiler` rejects `sw = na;`, so the real RDL names the reserved field `reserved`. The cross-check in `tests/test_rdl_parser.py` maps that field to RSVD as a documented deviation, because standard SystemRDL reads it as rw.
- **Snapshot:** `web/public/demo_snapshot.json` was regenerated with 12 records. The first eight keep their earlier reports. SHA-256 is `8505d512c7f51a209adea9e52ec6fea778b5c0c06baaeaf1b23a94bd6b584b55`.
- **Verification:** `python -m pytest -q tests/` passes 402 tests. `make -C tests` passes 62/62 (Icarus Verilog 12.0, cocotb 2.1.0). `npx tsc --noEmit` is clean. `npm test` passes 152/152. `python tests/mutate_isr.py` prints `ALL CHECKS AS EXPECTED`.
- **Limits:**
  - The WO check covers only direct reads. A read-modify-write of a WO register is not checked.
  - The WO belief starts at 0 for each replay and follows only the firmware's writes.
  - The RSVD check needs the RTL to store reserved bits. A masked reserved bit is not reported.
  - `README.md` still says the project has four bug classes. Those are the four from the project scope. WO and RSVD are not counted in that text.

### UART_CMD RMW support and review fixes
- **Scope:** Accept `UART_CMD |= (1U << FLUSH);` and `UART_CMD &= ~(1U << FLUSH);` (and the same forms with bit index 0..7) in the parser, and add a demo snippet for the set form. This supersedes the line above that says the parser rejects RMW forms.
- **Parser:** `engine/c_parser.py` already built RMW operations for `UART_CMD`. The line scanner rejected them, so it gains `FORM_CMD_OR` and `FORM_CMD_AND`. Bit indices in every `UART_CMD` form are limited to FLUSH or 0..7. The rejection case that asserted `UART_CMD |=` is an error was removed. Accept tests for the `|=` and `&=` forms replace it, and new rejection cases cover a clear with bit 8 and a set with an unknown bit name.
- **Runner:** `run_c_multi_source` needed no code change. Its `UART_CMD` path already calls `written_value` for the bus value, `detect_rsvd_writes`, and the belief model. `detect_wo_reads` checks only READ operations, so it does not apply to an RMW. The docstring now lists `UART_CMD`.
- **Snippet:** `WO_RMW_SNIPPET` (safe control, `UART_CMD |= (1U << FLUSH);`) sits after `WO_WRITE_ONLY_SNIPPET`. Its report is empty. The demo set is now 13 snippets. Updated: `engine/snippets.py`, `web/lib/reader.ts` (`DEMO_NAMES`), `web/__tests__/reader.test.ts`, `tests/test_snapshot.py`, `tests/test_backend_api.py`.
- **Tests:** `tests/test_wo_rsvd_engine.py` adds parser tests for `|=` and `&=`, `detect_rsvd_writes` with SET and CLR RMW ops, and `written_value` with parsed SET and CLR ops. `tests/test_wo_rsvd_rtl.py` adds a cocotb replay of `WO_RMW_SNIPPET` that checks the empty report and the RMW trace.
- **Snapshot:** `web/public/demo_snapshot.json` was regenerated with `python3 -m engine.demo run`. The new record follows `WO_WRITE_ONLY_SNIPPET`, and the other 12 records are unchanged. SHA-256 is `8cbbfeab281ff6d8d1878bcc117e8d6741e5c892417b6e375b363fd08342a27e`.
- **Limits:**
  - `UART_CMD` reserved bits use the field name `reserved` with no `sw` property, because `systemrdl-compiler` rejects `sw = na`. Standard SystemRDL reads that field as `rw`. RegSpectre maps it to RSVD by name, as a documented deviation checked in `tests/test_rdl_parser.py`.
  - The `believed` model for FLUSH tracks what firmware believes it wrote. A write sets the belief to 1. The RTL has no FLUSH storage and reads 0, so no check confirms a hardware pulse.
  - Hypothesis tests sample random inputs. A passing run shows no counterexample in the sampled cases. It is not a formal proof.
  - A read-modify-write of a WO bit is not checked against the bus read that the RMW performs.
- **Verification:** `pytest -q` passes 420 tests (402 before, plus 18). `make -C tests` passes 63/63 (Icarus Verilog, cocotb 2.1.0). `npx tsc --noEmit` is clean. `npm test` passes 152/152.

### SystemRDL register-map import wiring
- **Scope:** Two backend routes and a Studio page. DMA and watchdog checks are not part of this step. The import is for inspection only. Replays and the detector still use `engine/regmap.py`, which is built from `rtl/uart_ctrl.rdl`.
- **Backend:** `backend/rdl_import.py` holds the pure rules. `GET /api/regmap` parses `rtl/uart_ctrl.rdl` with `engine/rdl_parser.py` on each request and returns `{"registers": [...]}`. Each register has `name`, `addr`, `width` and `bits`. Each bit has `index`, `name` and `access` (W1C, RO, RTC, RW, WO or RSVD). `POST /api/regmap/import` takes `{"rdl": "<text>"}`. Text over 16384 bytes gets 400 `too_large`. A body that is not that shape gets 400 `invalid_request`. A parse error gets 422 `{"error": "rdl_error", "line": N, "message": "..."}`. The backend splits the parser's `line N:` prefix into the line field. `engine/rdl_parser.py` is unchanged. Imported addresses use the same base address as the engine, 0x40001000.
- **Studio:** `/regmap` shows the active map, read from `GET /api/regmap`, as a table with one row per bit. Below it is a textarea for SystemRDL text. The text is parsed 400 ms after the last edit, and the parse result shows as a table. A reply to an older edit is dropped. When the backend does not answer, the page says so and the textarea is disabled. The nav bar has a "Register map" link. `lib/regmap.ts` holds the strict response parsing. `components/RegisterMapPanel.tsx` holds the panel. `app/regmap.css` adds the WO and RSVD badge colours.
- **Tests:** `tests/test_backend_api.py` has 16 new tests (49 in the file). They cover the GET register list against `engine.regmap`, every access type, the import of a valid map, 422 errors with their line, the lexer error path, malformed bodies, the size boundary at 16384 bytes, and a check that no import calls `run_replays`. `web/__tests__/regmap.test.ts` has 23 tests on the parser and outcome mapping. `web/__tests__/RegisterMapPanel.test.tsx` has 7 tests on the panel, including the stale-reply case.
- **Verification:** `pytest -q` passes 436 tests. `make -C tests` passes 63/63. `npx tsc --noEmit` is clean. `npm test` passes 182/182. `npm run build` compiles and lists `/regmap`. I did not check the page in a browser.
- **Limits:**
  - The import changes nothing in the replays. The page says so.
  - The parser returns one record per bit, so the table has no field grouping. A wide field shows as `NAME[i]` for each bit.
  - `GET /api/regmap` reads the RDL file on each request. The file is small, so no cache was added.
  - A `sw = na` field, and a field named `reserved` with no `sw`, shows as RSVD, as in the engine map.

### DMA and Watchdog register-level checks
- **Scope:** Two bug classes, each with a buggy snippet and a safe control. The DMA class is a missing-config enable. The watchdog class is a feed without the key. Both registers are this project's own model, chosen to keep the checks deterministic. Neither is taken from a real IP.
- **RTL and RDL:** `rtl/uart_ctrl.rdl` and `rtl/uart_ctrl.sv` add `DMA_ADDR` at 0x18 (8-bit RW), `DMA_CTRL` at 0x1C (ENABLE, RW), `WDT_KEY` at 0x20 (8-bit WO) and `WDT_FEED` at 0x24 (KICK, RW). `DMA_CTRL` ENABLE is refused when `DMA_ADDR` is 0, and a 0 write always disables. `WDT_FEED` stores KICK only when the window opened by `WDT_KEY = 0x5A` is still open. Any bus write closes the window, and a read does not.
- **Parser:** `engine/c_parser.py` accepts `DMA_ADDR = <0..255>;`, `DMA_CTRL = (1U << ENABLE);`, `DMA_CTRL = 0U;`, `WDT_KEY = 0x5AU;` and `WDT_FEED = (1U << KICK);`. It rejects `|=` and `&=` on these registers, reads of them, values outside the field width, and any other bit name. A snippet may name only DMA_ADDR with DMA_CTRL, or only WDT_KEY with WDT_FEED.
- **Model and detectors:** `engine/intended_model.py` adds `wdt_window_before`. `engine/detector.py` adds `detect_dma_violations`, which reports only when an enable is lost while `DMA_ADDR` is 0, and `detect_wdt_violations`, which reports only when a feed is lost outside the window. Both use the written value as the intent. `intended_state` would keep an old enable for a `DMA_CTRL = 0U` write, which the detector would then report wrongly. The check is in `tests/test_dma_wdt_engine.py`.
- **Replay:** `run_c_multi_source` reads `DMA_ADDR` with `bus.peek` before each `DMA_CTRL` write, and tracks the feed window with `wdt_window_before`.
- **Snippets:** `DMA_MISSING_ADDR_SNIPPET` and `WDT_MISSING_KEY_SNIPPET` (bugs), `DMA_VALID_ENABLE_SNIPPET` and `WDT_VALID_FEED_SNIPPET` (controls). The demo set is now 17 snippets. Web contracts updated: `web/lib/types.ts`, `web/lib/reader.ts` (`DEMO_NAMES`, width 1 for `DMA_CTRL` and `WDT_FEED`), `ExampleCards.tsx`, `BugReportCards.tsx`, `overview/page.tsx` and `reader.test.ts`.
- **Pinned tests:** `tests/test_rdl_parser.py` pins the full register map, so it gains the four new registers. The SystemRDL cross-check covers them, since they use only `sw = rw` and `sw = w`.
- **Snapshot:** `web/public/demo_snapshot.json` was regenerated with `python3 -m engine.demo run`, so it has 17 records.
- **Limits:**
  - Only the missing-config DMA case is checked. Config-while-active is not.
  - `KICK` is a model that reads 1 only after an accepted feed. It is not a watchdog timer, and no timeout is modelled.
  - `KICK` is `sw = rw` because the RDL subset has no W1S access type.
  - `WDT_KEY` is WO and reads 0. The replay does not compare reads of it.
  - A lost DMA enable with a nonzero address is not reported by the DMA check.
- **Verification:** `pytest -q` passes 504 tests (459 before, plus 37 in `tests/test_dma_wdt_engine.py` and 8 from existing tests parametrized over the demo snippet list, which grew by four). `make -C tests` passes 77/77 (63 before, plus 14 new). `npx tsc --noEmit` is clean. `npm test` passes 183/183 (182 before, plus 1 new reader test).

### Backend regmap import hardening (commit 21c3699)
- **Review findings addressed:** `import_rdl` catches `RecursionError` as well as `ValueError`, so a parse that runs too deep returns 422 `rdl_error`, never 500. The parse runs through `run_in_threadpool`, so it does not block the event loop.
- **Body cap:** The raw request body is capped at `MAX_RAW_RDL_BYTES = 6 * 16384 + 64` before any JSON parsing. A `Content-Length` over the cap is refused before the body is read. A body with no length, or a wrong one, is counted as it streams and stops at the cap. The cap allows for `\uXXXX` escapes, which take six bytes per character.
- **Serving the active map:** `GET /api/regmap` returns `schema_to_json(REGISTERS)` from `engine.regmap`. It no longer re-parses `rtl/uart_ctrl.rdl` on each request.
- **Messages:** Error messages are cut to 500 characters, with line breaks flattened.
- **Tests:** 459 pytest tests passed at this commit. The new tests cover malformed bodies, the byte boundary (including multibyte UTF-8), the raw cap, error line and length, isolation of the map, and deep nesting.

### Honest DMA and watchdog scope, wrong-key and edge tests, mutant harness (commit ced3e17)
- **Scope notes:** The README now says the DMA and watchdog registers are DMA-style and watchdog-style registers on the same `uart_ctrl.sv` block. They check config-sequence bugs only, with no DMA transfer and no timeout counter. The known limits now name both guard conditions and the KICK read-back.
- **`WDT_KEY` range:** `WDT_KEY` accepts any value from 0 to 255, as a plain assignment only. Values above 0xFF are rejected, as are reads and `|=` or `&=`. The earlier test that rejected `WDT_KEY = 0x5BU` now expects it to be accepted, because a wrong key is a real case to replay. Only `0x5AU` opens the window.
- **Edge cases:** `DMA_ADDR = 0U; DMA_CTRL = (1U << ENABLE);` reports DMA_CTRL bit 0. `WDT_KEY = 0x5AU;` followed by `WDT_KEY = 0x00U;` and then a feed closes the window and reports WDT_FEED bit 0. A wrong key `0x5BU` leaves the window closed and reports. Each case has an engine test and a cocotb replay test.
- **Mutant harness:** `tests/mutate_dma_wdt.py` copies the repo and removes one guard from the RTL copy. It removes the `DMA_ADDR != 0` guard on `DMA_CTRL`, and then the feed-window guard on `WDT_FEED`. For each, it checks that the matching replay test fails with an empty report list. The baseline has no failing test. The output ends in `ALL CHECKS AS EXPECTED`.
- **Verification:** `pytest -q` passes 510 tests. `make -C tests` passes 80/80, which is the 77 from before plus three new replay tests. The DMA and watchdog mutant check passes.
