"""Zero-dependency parser for the SystemRDL 2.0 subset that describes RegSpectre registers.

Supported input:

    addrmap uart_ctrl {
        default regwidth = 32;
        default accesswidth = 32;
        reg {
            field {
                name = "TX done";
                sw = rw;
                onwrite = woclr;
            } TX_DONE[0:0] = 0;
        } UART_ISR @ 0x4;
    };

Rules:

- The addrmap holds reg instances, and each reg holds field instances.
- regwidth and accesswidth must use the default keyword inside addrmap. A plain regwidth = 32; is an error.
  name and desc are accepted with or without default.
- The field instance name is the identifier. A 1-bit field NAME gives the bit name NAME.
  A wider field gives the bit name NAME[i] for each register bit index i.
- The name property is display text. It is read and checked to be a string, and it is not used for bit names.
- Two fields in one register cannot share an instance name, even when their bit ranges do not overlap.
- Field properties: name, desc, hw (accepted, not used), sw, onwrite, onread.
- sw = rw is RW. sw = rw with onwrite = woclr is W1C. sw = r is RO. sw = r with onread = rclr is RTC.
  sw = w is WO.
- sw = na is a standard SystemRDL 2.0 accesstype. RegSpectre accepts it and maps it to RSVD for reserved-field
  modeling, and such a field takes no onwrite or onread. systemrdl-compiler 1.33.0 rejects sw = na; during
  elaboration (RDLCompileError), so the RSVD cases are checked by the parser unit tests, not by that cross-check.
  A field whose instance name is reserved and that has no sw property is also RSVD.
  A field named reserved with sw = rw is RW, because the sw property decides its access.
- Reset values after "=" are accepted and ignored.
- Register offsets are relative to base_addr. Each offset must be a multiple of regwidth / 8.

Errors raise ValueError with the line number of the offending property. When no property applies,
the line of the field or register keyword is reported.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

__all__ = ["parse_rdl", "load_rdl_file"]

_TOKEN_RE = re.compile(
    r"(?P<ws>[ \t\r\n]+)"
    r"|(?P<comment>//[^\n]*|/\*.*?\*/)"
    r"|(?P<string>\"[^\"\n]*\")"
    r"|(?P<number>0[xX][0-9a-fA-F]+|0[bB][01]+|[0-9]+)"
    r"|(?P<ident>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<punct>[{}\[\]();:=@,])",
    re.DOTALL,
)

_ADDRMAP_KEYS = frozenset({"name", "desc", "regwidth", "accesswidth"})
_REG_KEYS = frozenset({"name", "desc"})
_FIELD_KEYS = frozenset({"name", "desc", "hw", "sw", "onwrite", "onread"})
_SW_VALUES = frozenset({"rw", "r", "w", "na"})
_ONWRITE_VALUES = frozenset({"woclr"})
_ONREAD_VALUES = frozenset({"rclr"})


class _Token:
    __slots__ = ("kind", "value", "line")

    def __init__(self, kind: str, value: str, line: int) -> None:
        self.kind = kind
        self.value = value
        self.line = line


def _tokenize(text: str) -> list[_Token]:
    tokens: list[_Token] = []
    line = 1
    pos = 0
    while pos < len(text):
        match = _TOKEN_RE.match(text, pos)
        if match is None:
            if text.startswith("/*", pos):
                raise ValueError(f"line {line}: unterminated block comment")
            raise ValueError(f"line {line}: unexpected character {text[pos]!r}")
        value = match.group()
        kind = match.lastgroup
        if kind not in ("ws", "comment"):
            tokens.append(_Token(kind, value, line))
        line += value.count("\n")
        pos = match.end()
    tokens.append(_Token("eof", "", line))
    return tokens


def _to_int(tok: _Token) -> int:
    text = tok.value.lower()
    if text.startswith("0x"):
        return int(text[2:], 16)
    if text.startswith("0b"):
        return int(text[2:], 2)
    return int(text, 10)


@dataclass
class _Field:
    inst: str
    msb: int
    lsb: int
    sw: str | None
    onwrite: str | None
    onread: str | None
    reserved: bool
    line: int
    sw_line: int | None
    onwrite_line: int | None
    onread_line: int | None


@dataclass
class _Reg:
    inst: str
    offset: int
    fields: list[_Field]
    line: int


def _store(props: dict, key: str, value: object, line: int) -> None:
    if key in props:
        raise ValueError(f"line {line}: duplicate property {key!r}")
    props[key] = (value, line)


def _make_field(inst: _Token, props: dict, msb: int, lsb: int, line: int) -> _Field:
    def value_of(key: str):
        return props[key][0] if key in props else None

    def line_of(key: str) -> int | None:
        return props[key][1] if key in props else None

    name = value_of("name")
    if name is not None and not isinstance(name, str):
        name_line = line_of("name")
        raise ValueError(f"line {name_line}: field name must be a string")
    sw = value_of("sw")
    if sw is not None and sw not in _SW_VALUES:
        sw_line = line_of("sw")
        raise ValueError(f"line {sw_line}: unsupported sw value {sw!r}, expected rw, r, w or na")
    onwrite = value_of("onwrite")
    if onwrite is not None and onwrite not in _ONWRITE_VALUES:
        onwrite_line = line_of("onwrite")
        raise ValueError(f"line {onwrite_line}: unsupported onwrite value {onwrite!r}, expected woclr")
    onread = value_of("onread")
    if onread is not None and onread not in _ONREAD_VALUES:
        onread_line = line_of("onread")
        raise ValueError(f"line {onread_line}: unsupported onread value {onread!r}, expected rclr")
    reserved = sw == "na" or (sw is None and inst.value.lower() == "reserved")
    return _Field(
        inst=inst.value,
        msb=msb,
        lsb=lsb,
        sw=sw,
        onwrite=onwrite,
        onread=onread,
        reserved=reserved,
        line=line,
        sw_line=line_of("sw"),
        onwrite_line=line_of("onwrite"),
        onread_line=line_of("onread"),
    )


def _access(field: _Field) -> str:
    where = f"field {field.inst!r}"
    if field.reserved:
        if field.onwrite is not None:
            raise ValueError(f"line {field.onwrite_line}: {where} is reserved and takes no onwrite")
        if field.onread is not None:
            raise ValueError(f"line {field.onread_line}: {where} is reserved and takes no onread")
        return "RSVD"
    if field.sw is None:
        raise ValueError(f"line {field.line}: {where} has no sw property")
    if field.sw == "rw":
        if field.onread is not None:
            raise ValueError(f"line {field.onread_line}: {where}: onread = rclr needs sw = r")
        return "W1C" if field.onwrite == "woclr" else "RW"
    if field.sw == "r":
        if field.onwrite is not None:
            raise ValueError(f"line {field.onwrite_line}: {where}: onwrite needs sw = rw or w")
        return "RTC" if field.onread == "rclr" else "RO"
    if field.onwrite is not None:
        raise ValueError(f"line {field.onwrite_line}: {where}: sw = w takes no onwrite")
    if field.onread is not None:
        raise ValueError(f"line {field.onread_line}: {where}: sw = w takes no onread")
    return "WO"


class _Parser:
    def __init__(self, tokens: list[_Token]) -> None:
        self._tokens = tokens
        self._index = 0

    def _peek(self, offset: int = 0) -> _Token:
        return self._tokens[min(self._index + offset, len(self._tokens) - 1)]

    def _next(self) -> _Token:
        tok = self._tokens[self._index]
        if tok.kind != "eof":
            self._index += 1
        return tok

    @staticmethod
    def _fail(tok: _Token, message: str):
        found = "end of input" if tok.kind == "eof" else repr(tok.value)
        raise ValueError(f"line {tok.line}: {message}, found {found}")

    def _at_punct(self, value: str, offset: int = 0) -> bool:
        tok = self._peek(offset)
        return tok.kind == "punct" and tok.value == value

    def _expect_punct(self, value: str) -> _Token:
        tok = self._next()
        if tok.kind != "punct" or tok.value != value:
            self._fail(tok, f"expected {value!r}")
        return tok

    def _expect_ident(self, message: str) -> _Token:
        tok = self._next()
        if tok.kind != "ident":
            self._fail(tok, message)
        return tok

    def _expect_number(self, message: str) -> int:
        tok = self._next()
        if tok.kind != "number":
            self._fail(tok, message)
        return _to_int(tok)

    def _property(self, allowed: frozenset) -> tuple[str, object, int]:
        key = self._next()
        if key.kind != "ident" or key.value not in allowed:
            self._fail(key, f"expected a property from {sorted(allowed)}")
        self._expect_punct("=")
        value_tok = self._next()
        if value_tok.kind == "string":
            value: object = value_tok.value[1:-1]
        elif value_tok.kind == "number":
            value = _to_int(value_tok)
        elif value_tok.kind == "ident":
            value = value_tok.value
        else:
            self._fail(value_tok, "expected a string, number or word value")
        self._expect_punct(";")
        return key.value, value, key.line

    def parse_addrmap(self) -> tuple[dict, list[_Reg], int]:
        head = self._next()
        if head.kind != "ident" or head.value != "addrmap":
            self._fail(head, "expected addrmap at the start of the file")
        self._expect_ident("expected an addrmap name")
        self._expect_punct("{")
        props: dict = {}
        regs: list[_Reg] = []
        while not self._at_punct("}"):
            tok = self._peek()
            if tok.kind == "eof":
                self._fail(tok, "expected } to close addrmap")
            if tok.kind == "ident" and tok.value == "default" and self._peek(1).kind == "ident" and self._at_punct("=", 2):
                self._next()
                key, value, line = self._property(_ADDRMAP_KEYS)
                _store(props, key, value, line)
            elif tok.kind == "ident" and tok.value == "reg":
                regs.append(self._reg())
            elif tok.kind == "ident" and self._at_punct("=", 1):
                if tok.value in ("regwidth", "accesswidth"):
                    self._fail(tok, f"{tok.value} must use the default keyword inside addrmap")
                key, value, line = self._property(_ADDRMAP_KEYS)
                _store(props, key, value, line)
            else:
                self._fail(tok, "expected a property or reg inside addrmap")
        self._expect_punct("}")
        if self._at_punct(";"):
            self._next()
        tail = self._peek()
        if tail.kind != "eof":
            self._fail(tail, "unexpected text after the addrmap")
        return props, regs, head.line

    def _reg(self) -> _Reg:
        reg_tok = self._next()
        if self._peek().kind == "ident":
            self._fail(self._peek(), "named reg types are not supported, write reg { ... } NAME @ OFFSET;")
        self._expect_punct("{")
        fields: list[_Field] = []
        reg_props: dict = {}
        while not self._at_punct("}"):
            tok = self._peek()
            if tok.kind == "ident" and tok.value == "field":
                fields.append(self._field())
            elif tok.kind == "ident" and self._at_punct("=", 1):
                key, value, line = self._property(_REG_KEYS)
                _store(reg_props, key, value, line)
            else:
                self._fail(tok, "expected field or a property inside reg")
        self._expect_punct("}")
        inst = self._expect_ident("expected a register instance name after }")
        self._expect_punct("@")
        offset = self._expect_number("expected a register offset after @")
        self._expect_punct(";")
        return _Reg(inst.value, offset, fields, reg_tok.line)

    def _field(self) -> _Field:
        field_tok = self._next()
        self._expect_punct("{")
        props: dict = {}
        while not self._at_punct("}"):
            tok = self._peek()
            if tok.kind == "ident" and self._at_punct("=", 1):
                key, value, line = self._property(_FIELD_KEYS)
                _store(props, key, value, line)
            else:
                self._fail(tok, "expected a field property inside field")
        self._expect_punct("}")
        inst = self._expect_ident("expected a field instance name after }")
        self._expect_punct("[")
        msb = self._expect_number("expected a bit index after [")
        lsb = msb
        if self._at_punct(":"):
            self._next()
            lsb = self._expect_number("expected a bit index after :")
        self._expect_punct("]")
        if self._at_punct("="):
            self._next()
            self._expect_number("expected a reset value after =")
        self._expect_punct(";")
        return _make_field(inst, props, msb, lsb, field_tok.line)


def _build_schema(props: dict, regs: list[_Reg], base_addr: int, head_line: int) -> dict:
    if "regwidth" not in props:
        raise ValueError(f"line {head_line}: addrmap must set regwidth")
    regwidth, regwidth_line = props["regwidth"]
    if not isinstance(regwidth, int) or regwidth <= 0 or regwidth % 8 != 0:
        raise ValueError(f"line {regwidth_line}: regwidth must be a positive multiple of 8")

    stride = regwidth // 8
    schema: dict = {}
    owner_of_addr: dict = {}
    for reg in regs:
        if reg.inst in schema:
            raise ValueError(f"line {reg.line}: duplicate register {reg.inst!r}")
        if reg.offset % stride != 0:
            raise ValueError(f"line {reg.line}: offset of {reg.inst!r} is not a multiple of {stride} bytes")
        if not reg.fields:
            raise ValueError(f"line {reg.line}: register {reg.inst!r} has no fields")

        bits: dict = {}
        field_insts: set = set()
        width = 0
        for field in reg.fields:
            if field.inst in field_insts:
                raise ValueError(f"line {field.line}: field {field.inst!r} is declared twice in register {reg.inst!r}")
            field_insts.add(field.inst)
            if field.msb < field.lsb:
                raise ValueError(f"line {field.line}: field {field.inst!r} has msb {field.msb} below lsb {field.lsb}")
            if field.msb >= regwidth:
                raise ValueError(f"line {field.line}: field {field.inst!r} bit {field.msb} is outside regwidth {regwidth}")
            access = _access(field)
            for index in range(field.lsb, field.msb + 1):
                if index in bits:
                    raise ValueError(f"line {field.line}: field {field.inst!r} overlaps bit {index} of {reg.inst!r}")
                bit_name = field.inst if field.msb == field.lsb else f"{field.inst}[{index}]"
                bits[index] = (bit_name, access)
            width = max(width, field.msb + 1)

        addr = base_addr + reg.offset
        if addr in owner_of_addr:
            raise ValueError(f"line {reg.line}: {reg.inst!r} has the same address as {owner_of_addr[addr]!r}")
        owner_of_addr[addr] = reg.inst
        schema[reg.inst] = {"addr": addr, "width": width, "bits": bits}
    return schema


def parse_rdl(text: str, base_addr: int = 0) -> dict:
    """Parse SystemRDL text into the register map schema used by engine/regmap.py.

    The result maps each register instance name to {"addr", "width", "bits"}. The bits
    dict maps a bit index to (bit name, access), where access is one of RW, W1C, RO, RTC,
    WO or RSVD. base_addr is added to every register offset.
    """
    if not isinstance(text, str):
        raise TypeError("parse_rdl expects RDL text as a str")
    if not isinstance(base_addr, int) or isinstance(base_addr, bool) or base_addr < 0:
        raise ValueError("base_addr must be a non-negative integer")
    if text.startswith("\ufeff"):
        text = text[1:]
    props, regs, head_line = _Parser(_tokenize(text)).parse_addrmap()
    return _build_schema(props, regs, base_addr, head_line)


def load_rdl_file(path: str | Path, base_addr: int = 0) -> dict:
    """Read an RDL file as UTF-8 and parse it with parse_rdl. Errors name the file."""
    file_path = Path(path)
    text = file_path.read_text(encoding="utf-8")
    try:
        return parse_rdl(text, base_addr=base_addr)
    except ValueError as exc:
        raise ValueError(f"{file_path}: {exc}") from exc
