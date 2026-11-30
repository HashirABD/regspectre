"""Tests for engine/rdl_parser.py and for the RDL-backed register map in engine/regmap.py."""

import re
from pathlib import Path

import pytest

from engine import regmap
from engine.rdl_parser import load_rdl_file, parse_rdl

REPO_ROOT = Path(__file__).resolve().parents[1]
RDL_PATH = REPO_ROOT / "rtl" / "uart_ctrl.rdl"
SV_PATH = REPO_ROOT / "rtl" / "uart_ctrl.sv"
UART_BASE = 0x40001000

LEGACY_REGISTERS = {
    "UART_ISR": {
        "addr": 0x40001004,
        "width": 4,
        "bits": {
            0: ("TX_DONE", "W1C"),
            1: ("RX_READY", "RO"),
            2: ("PARITY_ERR", "W1C"),
            3: ("OVERRUN_ERR", "W1C"),
        },
    },
    "UART_RDR": {
        "addr": 0x40001008,
        "width": 8,
        "bits": {i: (f"RDR[{i}]", "RTC") for i in range(8)},
    },
    "UART_LOCK": {
        "addr": 0x4000100C,
        "width": 1,
        "bits": {0: ("UNLOCKED", "RO")},
    },
    "UART_CTRL": {
        "addr": 0x40001010,
        "width": 1,
        "bits": {0: ("ENABLE", "RW")},
    },
    "UART_CMD": {
        "addr": 0x40001014,
        "width": 8,
        "bits": {
            0: ("FLUSH", "WO"),
            **{i: (f"reserved[{i}]", "RSVD") for i in range(1, 8)},
        },
    },
    "DMA_ADDR": {
        "addr": 0x40001018,
        "width": 8,
        "bits": {i: (f"ADDR[{i}]", "RW") for i in range(8)},
    },
    "DMA_CTRL": {
        "addr": 0x4000101C,
        "width": 1,
        "bits": {0: ("ENABLE", "RW")},
    },
    "WDT_KEY": {
        "addr": 0x40001020,
        "width": 8,
        "bits": {i: (f"KEY[{i}]", "WO") for i in range(8)},
    },
    "WDT_FEED": {
        "addr": 0x40001024,
        "width": 1,
        "bits": {0: ("KICK", "RW")},
    },
}


# Helpers build small RDL texts. The instance name in inst carries the bit range, for example CMD[7:0].
def _field(name, inst, *props):
    lines = ["        field {", "            name = \"" + name + "\";"]
    lines += ["            " + prop for prop in props]
    lines.append("        } " + inst + " = 0;")
    return "\n".join(lines) + "\n"


def _reg(inst, offset, *fields):
    return "    reg {\n" + "".join(fields) + "    } " + inst + " @ " + offset + ";\n"


def _addrmap(*regs, regwidth=32):
    return ("addrmap test_map {\n    default regwidth = " + str(regwidth) + ";\n    default accesswidth = 32;\n" + "".join(regs) + "};\n")


_F = _field("F", "F[0:0]", "sw = rw;")


def test_rdl_file_parses_to_the_legacy_schema():
    assert load_rdl_file(RDL_PATH, base_addr=UART_BASE) == LEGACY_REGISTERS


def test_regmap_registers_are_unchanged():
    assert regmap.REGISTERS == LEGACY_REGISTERS


def test_regmap_addresses_are_derived_from_registers():
    assert regmap.ISR_ADDR == regmap.REGISTERS["UART_ISR"]["addr"] == 0x40001004
    assert regmap.RDR_ADDR == regmap.REGISTERS["UART_RDR"]["addr"] == 0x40001008


def test_regmap_exports_still_exist():
    for name in ("ISR_ADDR", "RDR_ADDR", "REGISTERS", "addr_to_name", "bit_name_to_index", "bit_type"):
        assert hasattr(regmap, name)


def test_rdl_offsets_are_added_to_the_base_address():
    schema = load_rdl_file(RDL_PATH)
    assert schema["UART_ISR"]["addr"] == 0x4
    assert schema["UART_RDR"]["addr"] == 0x8


def test_rtl_address_decode_matches_rdl_offsets():
    sv = SV_PATH.read_text(encoding="utf-8")
    decode = dict(re.findall(r"(ISR_ADDR|RDR_ADDR)\s*=\s*32\x27h([0-9A-Fa-f]+)", sv))
    assert set(decode) == {"ISR_ADDR", "RDR_ADDR"}
    schema = load_rdl_file(RDL_PATH)
    assert int(decode["ISR_ADDR"], 16) - UART_BASE == schema["UART_ISR"]["addr"]
    assert int(decode["RDR_ADDR"], 16) - UART_BASE == schema["UART_RDR"]["addr"]


def test_systemrdl_compiler_agrees_with_regmap():
    systemrdl = pytest.importorskip("systemrdl")
    from systemrdl.rdltypes import AccessType, OnReadType, OnWriteType

    def access_of(sw, onwrite, onread):
        # Map SystemRDL sw, onwrite and onread to RegSpectre access strings.
        if sw == AccessType.na:
            return "RSVD"
        if sw == AccessType.w:
            return "WO"
        if sw == AccessType.r:
            return "RTC" if onread == OnReadType.rclr else "RO"
        if sw == AccessType.rw:
            return "W1C" if onwrite == OnWriteType.woclr else "RW"
        raise AssertionError(f"unmapped sw access {sw!r}")

    compiler = systemrdl.RDLCompiler()
    compiler.compile_file(str(RDL_PATH))
    top = compiler.elaborate().top
    elaborated = {}
    for reg in top.children():
        bits = {}
        for field in reg.fields():
            if field.inst_name.lower() == "reserved":
                # RegSpectre deviation. A reserved field has no sw property, because systemrdl-compiler
                # rejects sw = na. RegSpectre reads it as RSVD. Standard SystemRDL reads it as rw.
                access = "RSVD"
            else:
                access = access_of(
                    field.get_property("sw"),
                    field.get_property("onwrite"),
                    field.get_property("onread"),
                )
            for index in range(field.low, field.high + 1):
                name = field.inst_name if field.high == field.low else f"{field.inst_name}[{index}]"
                bits[index] = (name, access)
        elaborated[reg.inst_name] = (UART_BASE + reg.raw_address_offset, bits)
    assert set(elaborated) == set(regmap.REGISTERS)
    for name, (addr, bits) in elaborated.items():
        assert addr == regmap.REGISTERS[name]["addr"]
        assert bits == regmap.REGISTERS[name]["bits"]


def test_systemrdl_compiler_agrees_on_rw_and_wo(tmp_path):
    systemrdl = pytest.importorskip("systemrdl")
    from systemrdl.rdltypes import AccessType

    rdl_file = tmp_path / "access_mix.rdl"
    with open(rdl_file, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(
            "addrmap access_mix {\n"
            "    default regwidth = 32;\n"
            "    default accesswidth = 32;\n"
            "    reg {\n"
            "        field {\n            sw = rw;\n        } RW_F[0:0] = 0;\n"
            "        field {\n            sw = w;\n        } WO_F[1:1] = 0;\n"
            "    } MIX @ 0x0;\n"
            "};\n"
        )

    # systemrdl-compiler 1.33.0 rejects sw = na; during elaborate() (RDLCompileError), so RSVD
    # is verified by test_sw_na_field_is_rsvd and test_reserved_instance_without_sw_is_rsvd instead.
    labels = {AccessType.rw: "RW", AccessType.w: "WO"}

    compiler = systemrdl.RDLCompiler()
    compiler.compile_file(str(rdl_file))
    top = compiler.elaborate().top
    elaborated = {}
    for reg in top.children():
        bits = {}
        for field in reg.fields():
            bits[field.low] = (field.inst_name, labels[field.get_property("sw")])
        elaborated[reg.inst_name] = {"addr": reg.raw_address_offset, "bits": bits}

    expected = load_rdl_file(rdl_file)
    assert elaborated == {name: {"addr": info["addr"], "bits": info["bits"]} for name, info in expected.items()}


def test_wo_field_with_sw_w_is_wo():
    text = _addrmap(_reg("CMD_REG", "0x0", _field("CMD", "CMD[7:0]", "sw = w;")))
    reg = parse_rdl(text)["CMD_REG"]
    assert reg["addr"] == 0
    assert reg["width"] == 8
    assert reg["bits"] == {i: (f"CMD[{i}]", "WO") for i in range(8)}


def test_sw_na_field_is_rsvd():
    text = _addrmap(_reg("SPARE_REG", "0x0", _field("SPARE", "SPARE[1:0]", "sw = na;")))
    assert parse_rdl(text)["SPARE_REG"]["bits"] == {0: ("SPARE[0]", "RSVD"), 1: ("SPARE[1]", "RSVD")}


def test_reserved_instance_without_sw_is_rsvd():
    text = _addrmap(_reg("PAD_REG", "0x0", _field("pad", "reserved[3:0]")))
    bits = parse_rdl(text)["PAD_REG"]["bits"]
    assert bits == {i: (f"reserved[{i}]", "RSVD") for i in range(4)}


def test_reserved_instance_with_sw_rw_is_rw_not_rsvd():
    text = _addrmap(_reg("PAD_REG", "0x0", _field("pad", "reserved[1:0]", "sw = rw;")))
    assert parse_rdl(text)["PAD_REG"]["bits"] == {0: ("reserved[0]", "RW"), 1: ("reserved[1]", "RW")}


def test_rw_field_is_rw():
    text = _addrmap(_reg("CFG", "0x0", _field("CFG", "CFG[0:0]", "sw = rw;")))
    assert parse_rdl(text)["CFG"]["bits"] == {0: ("CFG", "RW")}


def test_name_property_is_display_text_only():
    text = _addrmap(_reg("ISR", "0x0", _field("Transmit complete text", "TX_DONE[0:0]", "sw = rw;", "onwrite = woclr;")))
    assert parse_rdl(text)["ISR"]["bits"] == {0: ("TX_DONE", "W1C")}


def test_multi_bit_field_expands_to_one_name_per_bit():
    text = _addrmap(_reg("DATA", "0x0", _field("Low", "LO[7:0]", "sw = rw;"), _field("High", "HI[15:8]", "sw = r;")))
    reg = parse_rdl(text)["DATA"]
    assert reg["width"] == 16
    assert reg["bits"][0] == ("LO[0]", "RW")
    assert reg["bits"][7] == ("LO[7]", "RW")
    assert reg["bits"][8] == ("HI[8]", "RO")
    assert reg["bits"][15] == ("HI[15]", "RO")


def test_single_bit_field_with_rclr_is_rtc_under_its_own_name():
    text = _addrmap(_reg("FLAGS", "0x0", _field("FLAG", "FLAG[9]", "sw = r;", "onread = rclr;")))
    reg = parse_rdl(text)["FLAGS"]
    assert reg["bits"] == {9: ("FLAG", "RTC")}
    assert reg["width"] == 10


def test_bit_gap_gives_width_six_and_only_bits_zero_and_five():
    text = _addrmap(_reg("GAP", "0x0", _field("LOW", "LOW[0:0]", "sw = rw;"), _field("HIGH", "HIGH[5:5]", "sw = r;")))
    reg = parse_rdl(text)["GAP"]
    assert reg["width"] == 6
    assert set(reg["bits"]) == {0, 5}
    assert reg["bits"][0] == ("LOW", "RW")
    assert reg["bits"][5] == ("HIGH", "RO")


def test_woclr_field_is_w1c_and_comments_are_ignored():
    text = (
        "// file header comment\n"
        "/* block comment\n   spanning lines */\n"
        + _addrmap(_reg("ERR", "0x0", _field("ERR", "ERR[0:0]", "sw = rw;", "onwrite = woclr;")))
    )
    assert parse_rdl(text)["ERR"]["bits"] == {0: ("ERR", "W1C")}


def test_binary_literals_are_accepted_for_regwidth_and_bit_indexes():
    text = ("addrmap t {\n    default regwidth = 0b100000;\n    default accesswidth = 32;\n"
        + _reg("B_REG", "0x0", _field("B", "B[0b1:0b0]", "sw = rw;")) + "};\n")
    assert parse_rdl(text)["B_REG"]["bits"] == {0: ("B[0]", "RW"), 1: ("B[1]", "RW")}


def test_reg_and_addrmap_name_and_desc_are_accepted_without_default():
    text = ("addrmap t {\n    name = \"top\";\n    desc = \"test\";\n    default regwidth = 32;\n    reg {\n"
        + "        name = \"UART\";\n        desc = \"status\";\n" + _F + "    } R @ 0x0;\n};\n")
    assert parse_rdl(text)["R"]["bits"] == {0: ("F", "RW")}


def test_field_hw_and_desc_properties_are_accepted():
    text = _addrmap(_reg("H", "0x0", _field("H", "H[0:0]", "hw = r;", "desc = \"d\";", "sw = rw;")))
    assert parse_rdl(text)["H"]["bits"] == {0: ("H", "RW")}


def test_bom_is_stripped_before_parsing():
    text = _addrmap(_reg("R", "0x0", _F))
    assert parse_rdl("\ufeff" + text) == parse_rdl(text)


def test_truncated_input_reports_end_of_input():
    with pytest.raises(ValueError, match=re.escape("line 1: expected '{', found end of input")):
        parse_rdl("addrmap t")


def test_addrmap_closing_semicolon_is_optional():
    text = "addrmap t {\n    default regwidth = 32;\n" + _reg("R", "0x0", _F) + "}\n"
    assert parse_rdl(text)["R"]["bits"] == {0: ("F", "RW")}


def test_field_without_reset_value_is_accepted():
    text = (
        "addrmap t {\n    default regwidth = 32;\n    reg {\n"
        "        field {\n            sw = rw;\n        } F[0:0];\n"
        "    } R @ 0x0;\n};\n"
    )
    assert parse_rdl(text)["R"]["bits"] == {0: ("F", "RW")}


# Each case gives the exact line of the error. Lines are counted from 1 in the text.
MALFORMED_CASES = [
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = foo;"))), 7, "unsupported sw value", id="bad-sw"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = r;", "onwrite = woclr;"))), 8, "onwrite needs sw = rw or w", id="onwrite-on-read"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = rw;", "onread = rclr;"))), 8, "onread = rclr needs sw = r", id="onread-on-rw"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = rw;", "onwrite = wzc;"))), 8, "unsupported onwrite value", id="bad-onwrite"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = r;", "onread = foo;"))), 8, "unsupported onread value", id="bad-onread"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("A", "A[3:0]", "sw = rw;"), _field("B", "B[2:2]", "sw = rw;"))), 9, "overlaps bit 2", id="overlap"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("A", "A[9:9]", "sw = rw;")), regwidth=8), 5, "outside regwidth 8", id="beyond-regwidth"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("A", "A[0:3]", "sw = rw;"))), 5, "below lsb", id="msb-below-lsb"),
    pytest.param(_addrmap(_reg("R", "0x2", _F)), 4, "not a multiple of 4 bytes", id="unaligned-offset"),
    pytest.param(_addrmap(_reg("R", "0x0", _F), _reg("R", "0x8", _F)), 10, "duplicate register", id="duplicate-register"),
    pytest.param(_addrmap(_reg("R1", "0x0", _F), _reg("R2", "0x0", _F)), 10, "same address as", id="same-address"),
    pytest.param(_addrmap(_reg("R", "0x0")), 4, "has no fields", id="no-fields"),
    pytest.param("addrmap test_map {\n" + _reg("R", "0x0", _F) + "};\n", 1, "must set regwidth", id="missing-regwidth"),
    pytest.param("addrmap t {\n    default regwidth = 32;\n    reg {\n" + _F + "    } R;\n};\n", 8, "expected \x27@\x27", id="missing-offset"),
    pytest.param("addrmap t {\n    default regwidth = 32;\n    reg my_type {\n" + _F + "    } R @ 0x0;\n};\n", 3, "named reg types are not supported", id="named-reg-type"),
    pytest.param("addrmap t {\n    default regwidth = 32;\n    $\n};\n", 3, "unexpected character", id="bad-character"),
    pytest.param("addrmap t {\n    name = \"oops;\n", 2, "unexpected character", id="unterminated-string"),
    pytest.param("/* never closed\naddrmap t {}", 1, "unterminated block comment", id="unterminated-comment"),
    pytest.param("addrmap t {\n    default regwidth = 32;\n", 3, "end of input", id="missing-close-brace"),
    pytest.param("addrmap t {\n    default regwidth = 32;\n    default regwidth = 16;\n};\n", 3, "duplicate property", id="duplicate-property"),
    pytest.param("regmap t {};\n", 1, "expected addrmap", id="wrong-keyword"),
    pytest.param(_addrmap(_reg("R", "0x0", _F)) + "junk", 11, "unexpected text after the addrmap", id="trailing-text"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "onwrite_x = woclr;"))), 7, "expected a property from", id="unknown-field-property"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("A", "A[0:0]", "sw = rw;"), _field("A", "A[1:1]", "sw = rw;"))), 9, "declared twice in register", id="duplicate-field-instance"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("A", "A[3:0]", "sw = rw;"), _field("A", "A[7:4]", "sw = rw;"))), 9, "declared twice in register", id="duplicate-field-instance-no-overlap"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = na;", "onwrite = woclr;"))), 8, "is reserved and takes no onwrite", id="na-with-onwrite"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = na;", "onread = rclr;"))), 8, "is reserved and takes no onread", id="na-with-onread"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "reserved[0:0]", "onwrite = woclr;"))), 7, "is reserved and takes no onwrite", id="reserved-no-sw-with-onwrite"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = w;", "onwrite = woclr;"))), 8, "sw = w takes no onwrite", id="wo-with-onwrite"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = w;", "onread = rclr;"))), 8, "sw = w takes no onread", id="wo-with-onread"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]"))), 5, "has no sw property", id="no-sw"),
    pytest.param("addrmap t {\n    regwidth = 32;\n", 2, "must use the default keyword inside addrmap", id="plain-regwidth"),
    pytest.param("addrmap t {\n    default regwidth = 12;\n    default accesswidth = 32;\n" + _reg("R", "0x0", _F) + "};\n", 2, "regwidth must be a positive multiple of 8", id="regwidth-not-multiple-of-8"),
    pytest.param("addrmap t {\n    default regwidth = \"32\";\n" + _reg("R", "0x0", _F) + "};\n", 2, "regwidth must be a positive multiple of 8", id="regwidth-string"),
    pytest.param("addrmap t {\n    5;\n};\n", 2, "expected a property or reg inside addrmap", id="stray-token-in-addrmap"),
    pytest.param("addrmap {\n};\n", 1, "expected an addrmap name", id="addrmap-name-missing"),
    pytest.param("addrmap t {\n    default regwidth = 32;\n    reg {\n        5;\n    } R @ 0x0;\n};\n", 4, "expected field or a property inside reg", id="stray-token-in-reg"),
    pytest.param(_addrmap(_reg("R", "0x0", "        field {\n            5;\n        } F[0:0] = 0;\n")), 6, "expected a field property inside field", id="stray-token-in-field"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[x:0]", "sw = rw;"))), 8, "expected a bit index after [", id="bad-bit-index"),
    pytest.param(_addrmap(_reg("R", "0x0", _field("F", "F[0:0]", "sw = {;"))), 7, "expected a string, number or word value", id="bad-property-value"),
    pytest.param(_addrmap(_reg("R", "0x0", "        field {\n            name = 5;\n            sw = rw;\n        } F[0:0] = 0;\n")), 6, "field name must be a string", id="non-string-name"),
]


@pytest.mark.parametrize("text, line, fragment", MALFORMED_CASES)
def test_malformed_rdl_reports_exact_line_and_problem(text, line, fragment):
    with pytest.raises(ValueError) as info:
        parse_rdl(text)
    message = str(info.value)
    assert f"line {line}: " in message, message
    assert fragment in message, message


def test_parse_rdl_rejects_non_text_and_negative_base():
    with pytest.raises(TypeError):
        parse_rdl(123)
    with pytest.raises(ValueError):
        parse_rdl(_addrmap(_reg("R", "0x0", _F)), base_addr=-4)


def test_load_rdl_file_error_names_the_file_and_line(tmp_path):
    bad = tmp_path / "bad.rdl"
    bad.write_text("addrmap t {\n    $\n};\n", encoding="utf-8")
    with pytest.raises(ValueError) as info:
        load_rdl_file(bad)
    assert "bad.rdl" in str(info.value)
    assert "line 2: " in str(info.value)


def test_load_rdl_file_matches_parse_rdl(tmp_path):
    good = tmp_path / "good.rdl"
    text = _addrmap(_reg("R", "0x4", _F))
    good.write_text(text, encoding="utf-8")
    assert load_rdl_file(good, base_addr=0x1000) == parse_rdl(text, base_addr=0x1000)
