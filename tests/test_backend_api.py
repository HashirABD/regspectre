"""Backend API tests for the Studio Backend (design section 7.2).

The tests use FastAPI's TestClient. Every test that reaches POST /api/run
replaces backend.app.run_replays with a fake, so no simulator runs. This file
does not import cocotb.
"""

import copy
import fcntl
import json
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import backend.app
import engine.sim_runner
import engine.snapshot
from backend.rdl_import import MAX_RAW_RDL_BYTES, MAX_RDL_BYTES, _split_error, schema_to_json
from backend.validation import USER_SNIPPET, count_lines
from engine.sim_runner import SimulationBusy, SimulationFailed, SimulationTimeout
from engine.regmap import REGISTERS
from engine.snippets import DEMO_SNIPPET_NAMES, DEMO_SOURCES

FAKE_REPORT = '[\n  {"register": "UART_ISR", "bit": 3}\n]\n'
FAKE_STATE = {"register": "UART_ISR", "pre": 9, "post": 0}
DEMO_SOURCE_BY_NAME = dict(DEMO_SOURCES)
USER_C_SOURCE = "void h(void) {\n UART_ISR = (1U << TX_DONE);\n}\n"
LOOP_C_SOURCE = "void h(void) {\n for (;;) {}\n}\n"
U2028_SOURCE = "void h(void) {\u2028 UART_ISR = (1U << TX_DONE);\u2028}"
INVALID_BODIES = [
    b"{not json",
    b"[]",
    b'{"snippet": "ISR_RMW_SNIPPET", "x": 1}',
    b'{"snippet": "ISR_RMW_SNIPPET", "c_source": "void h(void) {}"}',
    b"{}",
    b'{"snippet": "NOT_A_NAME"}',
    b'{"snippet": 5}',
]
ORDER_CASES = ["oversized", "bad_name", "parser_error", "valid"]
CORS_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000"]


def _lines_snippet(n_statements):
    """Return a handler with n_statements assignment lines. Its line count is n_statements + 2."""
    return "void h(void) {\n" + " UART_ISR = (1U << TX_DONE);\n" * n_statements + "}\n"


def _default_records(runs):
    return [
        {
            "name": run["name"],
            "source": run["source"],
            "report": FAKE_REPORT,
            "replayed_state": FAKE_STATE,
        }
        for run in runs
    ]


def _raising(exc):
    def behaviour(runs, timeout_s):
        raise exc

    return behaviour


def _post_json(client, body):
    return client.post("/api/run", json=body)


def _post_raw(client, raw):
    return client.post("/api/run", content=raw, headers={"Content-Type": "application/json"})


def _post_regmap_json(client, body):
    return client.post("/api/regmap/import", json=body)


def _post_regmap_raw(client, raw):
    return client.post("/api/regmap/import", content=raw, headers={"Content-Type": "application/json"})


def _cors_preflight(client, origin):
    return client.options(
        "/api/run",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


def _order_body(case):
    if case == "oversized":
        return {"c_source": _lines_snippet(199)}
    if case == "bad_name":
        return {"snippet": "NOT_A_NAME"}
    if case == "parser_error":
        return {"c_source": LOOP_C_SOURCE}
    return {"c_source": USER_C_SOURCE}


def _expected_order_reply(case, busy):
    if case == "oversized":
        return 400, {"error": "too_large"}
    if case == "bad_name":
        return 400, {"error": "invalid_request"}
    if case == "parser_error":
        return 422, None
    if busy:
        return 409, {"error": "busy"}
    return 200, None


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(engine.sim_runner, "LOCK_PATH", tmp_path / ".sim.lock")
    monkeypatch.setattr(
        engine.snapshot,
        "SNAPSHOT_PATH",
        tmp_path / "snap" / "snap.json",
    )
    yield
    assert backend.app.SIM_LOCK.locked() is False, "the test left SIM_LOCK held"


@pytest.fixture
def client():
    return TestClient(backend.app.app)


@pytest.fixture
def fake(monkeypatch):
    """Return an installer. Call it as fake() or fake(behaviour=...); it returns the calls list."""

    def install(behaviour=None):
        calls = []

        def fake_run_replays(runs, timeout_s):
            calls.append((runs, timeout_s))
            if behaviour is not None:
                return behaviour(runs, timeout_s)
            return _default_records(runs)

        monkeypatch.setattr(backend.app, "run_replays", fake_run_replays)
        return calls

    return install


def test_status_is_false_at_start(client):
    response = client.get("/api/status")
    assert response.status_code == 200
    assert response.json() == {"busy": False}


def test_status_is_true_while_sim_lock_is_held(client):
    backend.app.SIM_LOCK.acquire()
    try:
        response = client.get("/api/status")
        assert response.json() == {"busy": True}
    finally:
        backend.app.SIM_LOCK.release()

    fd = os.open(engine.sim_runner.LOCK_PATH, os.O_CREAT | os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            response = client.get("/api/status")
            assert response.json() == {"busy": True}
        finally:
            fcntl.flock(fd, fcntl.LOCK_UN)
    finally:
        os.close(fd)


def test_snippets_return_all_entries_in_order(client):
    response = client.get("/api/snippets")
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) == len(DEMO_SNIPPET_NAMES) == 17
    for item in body:
        assert isinstance(item, dict)
        assert set(item) == {"name", "source"}
    assert [item["name"] for item in body] == list(DEMO_SNIPPET_NAMES)
    for item in body:
        assert item["source"] == DEMO_SOURCE_BY_NAME[item["name"]]


def test_demo_snippet_success_returns_exactly_report_and_state(client, fake):
    calls = fake()
    response = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"report", "replayed_state"}
    assert body["report"] == FAKE_REPORT
    assert body["replayed_state"] == FAKE_STATE
    assert len(calls) == 1
    runs, timeout_s = calls[0]
    assert runs == [{"name": "ISR_RMW_SNIPPET", "source": DEMO_SOURCE_BY_NAME["ISR_RMW_SNIPPET"]}]
    assert timeout_s == backend.app.RUN_TIMEOUT_S


def test_user_snippet_success_uses_user_name(client, fake):
    calls = fake()
    response = _post_json(client, {"c_source": USER_C_SOURCE})
    assert response.status_code == 200
    assert len(calls) == 1
    runs, _ = calls[0]
    assert runs == [{"name": USER_SNIPPET, "source": USER_C_SOURCE}]


def test_timeout_gives_504_without_report(client, fake):
    fake(behaviour=_raising(SimulationTimeout("x")))
    response = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert response.status_code == 504
    body = response.json()
    assert body == {"error": "timeout"}
    assert "report" not in body


def test_failed_replay_gives_500_with_one_line_message(client, fake):
    fake(behaviour=_raising(SimulationFailed("line one\nline two")))
    response = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert response.status_code == 500
    assert response.json() == {"error": "simulation_failed", "message": "line one line two"}


def test_runner_busy_gives_409(client, fake):
    fake(behaviour=_raising(SimulationBusy("x")))
    response = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert response.status_code == 409
    assert response.json() == {"error": "busy"}


def test_unexpected_error_gives_500_and_releases_lock(client, fake):
    attempts = []

    def raise_then_succeed(runs, timeout_s):
        attempts.append(runs)
        if len(attempts) == 1:
            raise RuntimeError("boom")
        return _default_records(runs)

    calls = fake(behaviour=raise_then_succeed)
    first = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert first.status_code == 500
    assert first.json() == {"error": "simulation_failed", "message": backend.app.UNEXPECTED_MESSAGE}
    assert backend.app.SIM_LOCK.locked() is False

    second = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert second.status_code == 200
    assert len(calls) == 2


@pytest.mark.parametrize("raw", INVALID_BODIES)
def test_invalid_bodies_give_400_invalid_request(client, fake, raw):
    calls = fake()
    response = _post_raw(client, raw)
    assert response.status_code == 400
    assert response.json() == {"error": "invalid_request"}
    assert calls == []


def test_bad_utf8_gives_400_invalid_request(client, fake):
    calls = fake()
    response = _post_raw(client, b"\xff\xfe")
    assert response.status_code == 400
    assert response.json() == {"error": "invalid_request"}
    assert calls == []


@pytest.mark.parametrize("busy", [False, True])
@pytest.mark.parametrize("case", ORDER_CASES)
def test_order_matrix(client, fake, busy, case):
    calls = fake()
    body = _order_body(case)
    if busy:
        backend.app.SIM_LOCK.acquire()
    try:
        response = _post_json(client, body)
        assert backend.app.SIM_LOCK.locked() is busy
    finally:
        if busy:
            backend.app.SIM_LOCK.release()

    status, reply = _expected_order_reply(case, busy)
    assert response.status_code == status
    reply_body = response.json()
    if case == "parser_error":
        assert reply_body["error"] == "parser_error"
        assert reply_body["line"] == 2
        assert "message" in reply_body
    elif status == 200:
        assert set(reply_body) == {"report", "replayed_state"}
    else:
        assert reply_body == reply
    assert len(calls) == (1 if status == 200 else 0)


@pytest.mark.parametrize("origin", CORS_ORIGINS)
def test_cors_preflight_allows_local_studio_origins(client, origin):
    response = _cors_preflight(client, origin)
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin


def test_cors_rejects_other_origin(client):
    response = _cors_preflight(client, "http://evil.example:3000")
    assert "access-control-allow-origin" not in response.headers


def test_snapshot_is_not_created_or_changed_by_a_run(client, fake):
    fake()
    snapshot_path = engine.snapshot.SNAPSHOT_PATH
    assert not snapshot_path.exists()
    response = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert response.status_code == 200
    assert not snapshot_path.exists()

    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    snapshot_path.write_bytes(b"old\n")
    response = _post_json(client, {"snippet": "ISR_RMW_SNIPPET"})
    assert response.status_code == 200
    assert snapshot_path.read_bytes() == b"old\n"


def test_no_0_0_0_0_text_in_backend():
    backend_dir = Path(__file__).resolve().parents[1] / "backend"
    files = sorted(backend_dir.rglob("*.py"))
    assert files, "no Python files found under backend/"
    offenders = [str(path) for path in files if "0.0.0.0" in path.read_text(encoding="utf-8")]
    assert offenders == []


def test_200_lines_is_accepted(client, fake):
    text = _lines_snippet(198)
    assert count_lines(text) == 200
    calls = fake()
    response = _post_json(client, {"c_source": text})
    assert response.status_code == 200
    assert len(calls) == 1


def test_201_lines_is_too_large(client, fake):
    text = _lines_snippet(199)
    assert count_lines(text) == 201
    calls = fake()
    response = _post_json(client, {"c_source": text})
    assert response.status_code == 400
    assert response.json() == {"error": "too_large"}
    assert calls == []


def test_u2028_counts_as_one_line_and_is_accepted(client, fake):
    assert count_lines(U2028_SOURCE) == 1
    calls = fake()
    response = _post_raw(client, json.dumps({"c_source": U2028_SOURCE}).encode("utf-8"))
    assert response.status_code == 200
    assert len(calls) == 1


# SystemRDL register-map import. The imported map is for inspection only, and no test here runs a simulation.

REGMAP_VALID_RDL = """addrmap demo {
    default regwidth = 32;
    default accesswidth = 32;
    reg {
        field { sw = rw; onwrite = woclr; } EVT[0:0] = 0;
        field { sw = r; } READY[1:1] = 0;
        field { sw = r; onread = rclr; } DATA[3:2] = 0;
        field { sw = w; } KICK[4:4] = 0;
        field { } reserved[7:5] = 0;
    } DEMO @ 0x0;
};
"""
REGMAP_INVALID_BODIES = [
    b"{not json",
    b"[]",
    b'{"rdl": 5}',
    b"{}",
    b'{"rdl": "addrmap x {};", "extra": 1}',
    b'{"text": "addrmap x {};"}',
]


def test_regmap_get_returns_the_rdl_registers_with_the_engine_map_addresses(client):
    response = client.get("/api/regmap")
    assert response.status_code == 200
    by_name = {reg["name"]: reg for reg in response.json()["registers"]}
    assert list(by_name) == [
        "UART_ISR", "UART_RDR", "UART_LOCK", "UART_CTRL", "UART_CMD",
        "DMA_ADDR", "DMA_CTRL", "WDT_KEY", "WDT_FEED",
    ]
    for name, reg in REGISTERS.items():
        assert by_name[name]["addr"] == reg["addr"]
        assert by_name[name]["width"] == reg["width"]
        assert [(b["index"], b["name"], b["access"]) for b in by_name[name]["bits"]] == [
            (index, bit_name, access) for index, (bit_name, access) in sorted(reg["bits"].items())
        ]


def test_regmap_get_covers_every_access_type(client):
    response = client.get("/api/regmap")
    accesses = {bit["access"] for reg in response.json()["registers"] for bit in reg["bits"]}
    assert accesses == {"W1C", "RO", "RTC", "RW", "WO", "RSVD"}


def test_regmap_get_flush_is_wo_and_reserved_bits_are_rsvd(client):
    cmd = next(reg for reg in client.get("/api/regmap").json()["registers"] if reg["name"] == "UART_CMD")
    assert cmd["bits"][0] == {"index": 0, "name": "FLUSH", "access": "WO"}
    assert cmd["bits"][1] == {"index": 1, "name": "reserved[1]", "access": "RSVD"}


def test_regmap_import_valid_rdl_returns_the_parsed_registers(client, fake):
    calls = fake()
    response = _post_regmap_json(client, {"rdl": REGMAP_VALID_RDL})
    assert response.status_code == 200
    registers = response.json()["registers"]
    assert [reg["name"] for reg in registers] == ["DEMO"]
    assert registers[0]["addr"] == 0x40001000
    assert registers[0]["width"] == 8
    assert [(b["index"], b["name"], b["access"]) for b in registers[0]["bits"]] == [
        (0, "EVT", "W1C"),
        (1, "READY", "RO"),
        (2, "DATA[2]", "RTC"),
        (3, "DATA[3]", "RTC"),
        (4, "KICK", "WO"),
        (5, "reserved[5]", "RSVD"),
        (6, "reserved[6]", "RSVD"),
        (7, "reserved[7]", "RSVD"),
    ]
    assert calls == []


def test_regmap_import_of_an_addrmap_with_no_regs_returns_an_empty_list(client):
    response = _post_regmap_json(client, {"rdl": "addrmap empty {\n    default regwidth = 32;\n};\n"})
    assert response.status_code == 200
    assert response.json() == {"registers": []}


def test_regmap_import_unsupported_sw_value_returns_422_with_its_line(client, fake):
    calls = fake()
    text = REGMAP_VALID_RDL.replace("sw = w;", "sw = q;")
    response = _post_regmap_json(client, {"rdl": text})
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "rdl_error"
    assert body["line"] == 8
    assert "unsupported sw value 'q'" in body["message"]
    assert calls == []


def test_regmap_import_structure_error_returns_422_with_its_line(client):
    response = _post_regmap_json(client, {"rdl": "addrmap demo {\n    default regwidth = 32;\n    @\n};\n"})
    assert response.status_code == 422
    assert response.json()["error"] == "rdl_error"
    assert response.json()["line"] == 3
    assert "expected a property or reg inside addrmap" in response.json()["message"]


def test_regmap_import_lexer_error_returns_422_with_line_split_from_message(client):
    response = _post_regmap_json(client, {"rdl": "addrmap demo { ! }"})
    assert response.status_code == 422
    assert response.json() == {
        "error": "rdl_error",
        "line": 1,
        "message": "unexpected character '!'",
    }


@pytest.mark.parametrize("raw", REGMAP_INVALID_BODIES)
def test_regmap_import_malformed_body_returns_400_invalid_request(client, fake, raw):
    calls = fake()
    response = _post_regmap_raw(client, raw)
    assert response.status_code == 400
    assert response.json() == {"error": "invalid_request"}
    assert calls == []


def test_regmap_import_text_over_16384_bytes_returns_too_large(client):
    response = _post_regmap_json(client, {"rdl": " " * 16385})
    assert response.status_code == 400
    assert response.json() == {"error": "too_large"}


def test_regmap_import_text_of_exactly_16384_bytes_is_parsed(client):
    response = _post_regmap_json(client, {"rdl": " " * 16384})
    assert response.status_code == 422
    assert response.json()["error"] == "rdl_error"


# Hardening for POST /api/regmap/import and GET /api/regmap.


@pytest.mark.parametrize(
    "raw",
    [
        b'{"rdl": null}',
        b'{"rdl": "addrmap x {};", "extra": 1}',
        b'[{"rdl": "addrmap x {};"}]',
        b'{"rdl": "\xff"}',
        b'{"rdl": "\\ud800"}',
    ],
    ids=["null-text", "extra-key", "array-body", "invalid-utf8", "lone-surrogate"],
)
def test_regmap_import_bad_body_shapes_return_400_invalid_request(client, fake, raw):
    calls = fake()
    response = _post_regmap_raw(client, raw)
    assert response.status_code == 400
    assert response.json() == {"error": "invalid_request"}
    assert calls == []


def test_regmap_import_empty_text_is_a_422_at_line_1(client):
    response = _post_regmap_json(client, {"rdl": ""})
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "rdl_error"
    assert body["line"] == 1
    assert body["message"].startswith("expected addrmap")


def test_regmap_import_byte_limit_is_exact_for_ascii(client):
    accepted = _post_regmap_json(client, {"rdl": " " * MAX_RDL_BYTES})
    assert accepted.status_code == 422
    assert accepted.json()["error"] == "rdl_error"
    rejected = _post_regmap_json(client, {"rdl": " " * (MAX_RDL_BYTES + 1)})
    assert rejected.status_code == 400
    assert rejected.json() == {"error": "too_large"}


def test_regmap_import_byte_limit_counts_utf8_bytes_not_characters(client):
    # "é" is two bytes in UTF-8. 8192 of them are exactly 16384 bytes. 8193 are 16386 bytes,
    # which is 8193 characters, so a character count would wrongly accept them.
    fits = json.dumps({"rdl": "é" * 8192}, ensure_ascii=False).encode("utf-8")
    over = json.dumps({"rdl": "é" * 8193}, ensure_ascii=False).encode("utf-8")
    accepted = _post_regmap_raw(client, fits)
    assert accepted.status_code == 422
    assert accepted.json()["error"] == "rdl_error"
    rejected = _post_regmap_raw(client, over)
    assert rejected.status_code == 400
    assert rejected.json() == {"error": "too_large"}


def test_regmap_import_raw_body_over_the_cap_is_too_large_before_parsing(client, fake):
    calls = fake()
    raw = b'{"rdl": "addrmap x {};", "pad": "' + b"x" * MAX_RAW_RDL_BYTES + b'"}'
    response = _post_regmap_raw(client, raw)
    assert response.status_code == 400
    assert response.json() == {"error": "too_large"}
    assert calls == []


def test_regmap_import_raw_body_at_the_cap_is_read_and_checked_as_json(client):
    prefix = b'{"rdl": "addrmap x {};", "pad": "'
    suffix = b'"}'
    raw = prefix + b"x" * (MAX_RAW_RDL_BYTES - len(prefix) - len(suffix)) + suffix
    assert len(raw) == MAX_RAW_RDL_BYTES
    response = _post_regmap_raw(client, raw)
    # The extra key makes the body invalid. It is not too large, so the request reached the shape check.
    assert response.status_code == 400
    assert response.json() == {"error": "invalid_request"}


def test_regmap_import_declared_content_length_over_the_cap_is_refused(client, fake):
    calls = fake()
    response = client.post(
        "/api/regmap/import",
        content=b'{"rdl": "addrmap x {};"}',
        headers={"Content-Type": "application/json", "Content-Length": str(MAX_RAW_RDL_BYTES + 1)},
    )
    assert response.status_code == 400
    assert response.json() == {"error": "too_large"}
    assert calls == []


def test_regmap_import_streamed_body_without_content_length_stops_at_the_cap(client):
    chunk = b"x" * 4096
    chunks = [chunk] * (MAX_RAW_RDL_BYTES // 4096 + 2)
    response = client.post(
        "/api/regmap/import",
        content=iter(chunks),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    assert response.json() == {"error": "too_large"}


def test_regmap_import_422_has_exact_line_and_a_single_line_message(client):
    text = REGMAP_VALID_RDL.replace("sw = w;", "sw = q;")
    response = _post_regmap_json(client, {"rdl": text})
    assert response.status_code == 422
    body = response.json()
    assert body["line"] == 8
    assert "\r" not in body["message"]
    assert "\n" not in body["message"]
    assert len(body["message"]) <= 500


def test_regmap_import_long_error_message_is_cut_to_500_characters(client):
    long_name = "a" * 600
    text = (
        "addrmap demo {\n"
        "    default regwidth = 32;\n"
        "    reg {\n"
        f"        field {{ sw = {long_name}; }} F[0:0] = 0;\n"
        "    } R @ 0x0;\n"
        "};\n"
    )
    response = _post_regmap_json(client, {"rdl": text})
    body = response.json()
    assert response.status_code == 422
    assert body["line"] == 4
    assert len(body["message"]) == 500


def test_split_error_flattens_line_breaks_and_keeps_the_line_number():
    assert _split_error("line 3: a\r\nb\rc") == (3, "a  b c")
    assert _split_error("no prefix here") == (1, "no prefix here")


def test_regmap_import_does_not_change_the_active_map_or_the_engine_registers(client):
    before_get = client.get("/api/regmap").json()
    before_registers = copy.deepcopy(REGISTERS)
    assert _post_regmap_json(client, {"rdl": REGMAP_VALID_RDL}).status_code == 200
    assert _post_regmap_json(client, {"rdl": REGMAP_VALID_RDL.replace("sw = w;", "sw = q;")}).status_code == 422
    assert client.get("/api/regmap").json() == before_get
    assert REGISTERS == before_registers


def test_regmap_get_matches_engine_registers_including_uart_cmd_at_0x40001014(client):
    expected = {
        "registers": [
            {
                "name": name,
                "addr": reg["addr"],
                "width": reg["width"],
                "bits": [
                    {"index": index, "name": bit_name, "access": access}
                    for index, (bit_name, access) in sorted(reg["bits"].items())
                ],
            }
            for name, reg in REGISTERS.items()
        ]
    }
    body = client.get("/api/regmap").json()
    assert body == expected
    assert body == schema_to_json(REGISTERS)
    cmd = next(reg for reg in body["registers"] if reg["name"] == "UART_CMD")
    assert cmd["addr"] == 0x40001014


@pytest.mark.parametrize(
    "unit",
    ["addrmap x {", "{", "reg {", "field {", "default ", "addrmap x { default regwidth = 32; reg {\n"],
    ids=["addrmap", "brace", "reg", "field", "default", "reg-in-addrmap"],
)
def test_regmap_import_deeply_nested_input_is_422_never_500(client, unit):
    text = unit * (MAX_RDL_BYTES // len(unit))
    response = _post_regmap_json(client, {"rdl": text})
    assert response.status_code == 422
    assert response.json()["error"] == "rdl_error"
