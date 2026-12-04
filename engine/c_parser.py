"""C-subset parser for firmware snippets.

Turns a small, fixed subset of C into a list of Operation records. This is not
a C compiler. Register names and bit names come from engine/regmap.py.

Supported statements:
    UART_ISR = (1U << BIT);       direct assignment, kind WRITE
    UART_ISR |= (1U << BIT);      compound OR, kind RMW, mode SET
    UART_ISR &= ~(1U << BIT);     compound AND, kind RMW, mode CLR
    uint32_t s = UART_ISR;        read into a local, kind READ
    uint8_t d = UART_RDR;         read-to-clear read, kind READ
    void name(void) { ... }      handler scope marker; ops inside get handler=name
    UART_LOCK = 0xA5U;            unlock key, kind WRITE; opens the UART_CTRL window
    UART_CTRL = (1U << ENABLE);   protected write, kind WRITE
    volatile uint32_t *p = (volatile uint32_t *)0x40001004;   peripheral pointer alias
    uint32_t v = *p;              read through an alias, Operation.via = "p", volatile per declaration
    *p |= (1U << BIT);            write through an alias, kind RMW
    UART_CMD = (1U << BIT);       UART_CMD write, BIT is FLUSH or 0..7; also UART_CMD = 0U;
    UART_CMD |= (1U << BIT);      UART_CMD compound OR, kind RMW, mode SET
    UART_CMD &= ~(1U << BIT);     UART_CMD compound AND, kind RMW, mode CLR
Pointer aliases are limited to UART_ISR, UART_LOCK and UART_CTRL, with uint8_t or uint32_t types.
UART_RDR has no alias form. A snippet names UART_ISR only, UART_RDR only, or UART_LOCK with UART_CTRL.

Operation.mask is the named bit mask M. For CLR it is the set of bits cleared.
Allowed expressions: (1U << BIT), where BIT is a bit name of the target register
or an integer 0..31; integer constants (decimal or hex); ~, | and &.
Anything else raises ParseError with the 1-based line of the offending token.
"""

import re
from dataclasses import dataclass

from engine.regmap import REGISTERS, addr_to_name, bit_name_to_index

MASK32 = 0xFFFFFFFF

KIND_WRITE = "WRITE"
KIND_RMW = "RMW"
KIND_READ = "READ"
MODE_SET = "SET"
MODE_CLR = "CLR"

_TYPES = {"uint8_t", "uint16_t", "uint32_t"}
_ALIAS_TYPES = {"uint8_t", "uint32_t"}
_LOOP_KEYWORDS = {"for", "while", "do"}
_CONDITIONAL_KEYWORDS = {"if", "else", "switch", "case", "default"}
_OTHER_KEYWORDS = {
    "return", "goto", "break", "continue", "int", "unsigned", "char", "short",
    "long", "volatile", "const", "static", "struct", "union", "enum", "typedef",
    "sizeof",
}
_POINTER_TOKENS = {"*", "->", "[", "]"}
_ALLOWED_OPS = {"=", "|=", "&=", "|", "&", "~", "(", ")", ";", "<<", "{", "}"}

_TOKEN_RE = re.compile(
    r"(?P<num>0[xX][0-9A-Fa-f]+[uUlL]*|[0-9]+[uUlL]*)"
    r"|(?P<id>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<op><<|->|\|=|&=|[^\sA-Za-z0-9_])"
    r"|\s+"
)


NO_HANDLER = "no handler definition: a User_Snippet must contain void NAME(void) { ... }"
OUTSIDE = "statement outside a handler definition"
BOTH_REGISTERS = (
    "a User_Snippet may name only UART_ISR, only UART_RDR, only UART_LOCK with UART_CTRL, "
    "only UART_CMD, only DMA_ADDR with DMA_CTRL, or only WDT_KEY with WDT_FEED"
)
BLOCK_COMMENT = "block comments must open and close on the same line"
NESTED = "handler definitions cannot be nested"
STRAY_BRACE = "'}' without an open handler definition"
HEADER_FORM = "handler header must be void NAME(void) { with each statement on its own line"
NOT_CLOSED = "handler definition is not closed with '}'"

W = r"(?:TX_DONE|PARITY_ERR|OVERRUN_ERR)"

FORM_ASSIGN   = re.compile(r"UART_ISR\s*=\s*\(\s*1U\s*<<\s*" + W + r"\s*\)\s*;")
FORM_OR       = re.compile(r"UART_ISR\s*\|=\s*\(\s*1U\s*<<\s*" + W + r"\s*\)\s*;")
FORM_AND      = re.compile(r"UART_ISR\s*&=\s*~\s*\(\s*1U\s*<<\s*" + W + r"\s*\)\s*;")
FORM_DECL     = re.compile(r"(?:uint8_t|uint32_t)\s+[A-Za-z_]\w*\s*=\s*UART_(?:ISR|RDR|CMD)\s*;")
# UART_CMD writes: a set of one bit by name (FLUSH) or by index (0..7), or a clear to 0.
_CMD_BIT = r"(?:FLUSH|[0-7])"
FORM_CMD_WRITE = re.compile(r"UART_CMD\s*=\s*(?:\(\s*1U\s*<<\s*" + _CMD_BIT + r"\s*\)|0[uU]?)\s*;")
FORM_CMD_OR    = re.compile(r"UART_CMD\s*\|=\s*\(\s*1U\s*<<\s*" + _CMD_BIT + r"\s*\)\s*;")
FORM_CMD_AND   = re.compile(r"UART_CMD\s*&=\s*~\s*\(\s*1U\s*<<\s*" + _CMD_BIT + r"\s*\)\s*;")
# DMA and watchdog writes. DMA_ADDR takes a value (parse() checks 0..255). DMA_CTRL takes the ENABLE
# bit or 0. WDT_KEY takes a value 0..255 (parse() checks the range), and WDT_FEED takes only the KICK bit.
# None of them has an RMW form.
FORM_DMA_ADDR  = re.compile(r"DMA_ADDR\s*=\s*(?:0[xX][0-9A-Fa-f]+|[0-9]+)[uU]?\s*;")
FORM_DMA_CTRL  = re.compile(r"DMA_CTRL\s*=\s*(?:\(\s*1U\s*<<\s*ENABLE\s*\)|0[uU]?)\s*;")
FORM_WDT_KEY   = re.compile(r"WDT_KEY\s*=\s*(?:0[xX][0-9A-Fa-f]+|[0-9]+)[uU]?\s*;")
FORM_WDT_FEED  = re.compile(r"WDT_FEED\s*=\s*\(\s*1U\s*<<\s*KICK\s*\)\s*;")
HANDLER_OPEN  = re.compile(r"void\s+[A-Za-z_]\w*\s*\(\s*void\s*\)\s*\{")
HANDLER_EMPTY = re.compile(r"void\s+[A-Za-z_]\w*\s*\(\s*void\s*\)\s*\{\s*\}")

RDR_WRITE      = re.compile(r"UART_RDR\s*[|&]?=")
ISR_WRITE      = re.compile(r"UART_ISR\s*[|&]?=")
REG_DECL_OTHER = re.compile(r"\w+\s+[A-Za-z_]\w*\s*=\s*UART_(?:ISR|RDR|CMD)\s*;")
REG_NAME       = re.compile(r"\b(UART_ISR|UART_RDR|UART_LOCK|UART_CTRL|UART_CMD|DMA_ADDR|DMA_CTRL|WDT_KEY|WDT_FEED)\b")
ADDR_LITERAL   = re.compile(r"0[xX][0-9A-Fa-f]+")
# Register sets a snippet may name. Each one is listed in full, so a snippet naming one of
# them and nothing else is accepted.
ALLOWED_REGISTER_SETS = (
    frozenset({"UART_ISR"}),
    frozenset({"UART_RDR"}),
    frozenset({"UART_LOCK", "UART_CTRL"}),
    frozenset({"UART_CMD"}),
    frozenset({"DMA_ADDR", "DMA_CTRL"}),
    frozenset({"WDT_KEY", "WDT_FEED"}),
)
_ALIAS_TYPE = r"(?:uint8_t|uint32_t)"
_ENABLE_OR_ISR_BIT = r"(?:TX_DONE|PARITY_ERR|OVERRUN_ERR|ENABLE)"
FORM_LOCK_KEY    = re.compile(r"UART_LOCK\s*=\s*0[xX][Aa]5[uU]?\s*;")
FORM_CTRL_SET    = re.compile(r"UART_CTRL\s*=\s*\(\s*1U\s*<<\s*ENABLE\s*\)\s*;")
FORM_ALIAS_DECL  = re.compile(
    r"(?:volatile\s+)?" + _ALIAS_TYPE + r"\s*\*\s*[A-Za-z_]\w*\s*=\s*\(\s*(?:volatile\s+)?"
    + _ALIAS_TYPE + r"\s*\*\s*\)\s*0[xX][0-9A-Fa-f]+\s*;"
)
FORM_ALIAS_READ  = re.compile(_ALIAS_TYPE + r"\s+[A-Za-z_]\w*\s*=\s*\*\s*[A-Za-z_]\w*\s*;")
FORM_ALIAS_ASSIGN = re.compile(r"\*\s*[A-Za-z_]\w*\s*=\s*\(\s*1U\s*<<\s*" + _ENABLE_OR_ISR_BIT + r"\s*\)\s*;")
FORM_ALIAS_OR    = re.compile(r"\*\s*[A-Za-z_]\w*\s*\|=\s*\(\s*1U\s*<<\s*" + _ENABLE_OR_ISR_BIT + r"\s*\)\s*;")
FORM_ALIAS_AND   = re.compile(
    r"\*\s*[A-Za-z_]\w*\s*&=\s*~\s*\(\s*1U\s*<<\s*" + _ENABLE_OR_ISR_BIT + r"\s*\)\s*;"
)


class ParseError(Exception):
    """An unsupported or malformed construct. Names the 1-based line."""

    def __init__(self, line, message):
        super().__init__(f"line {line}: {message}")
        self.line = line
        self.message = message


class SymbolError(ParseError):
    """A register or bit name that is not in regmap."""


@dataclass
class Operation:
    kind: str
    reg: str
    mask: int
    mode: str = ""
    c_line: int | None = None
    handler: str = ""
    # Name of the pointer alias the access goes through, or "" for a direct register name.
    via: str = ""
    # False when the alias is declared without volatile. Direct register names are always volatile.
    volatile: bool = True


@dataclass(frozen=True)
class _Token:
    kind: str
    text: str
    line: int


def _tokenize(snippet):
    tokens = []
    for line_no, raw in enumerate(snippet.splitlines(), start=1):
        line = re.sub(r"/\*.*?\*/", " ", raw).split("//", 1)[0]
        pos = 0
        while pos < len(line):
            m = _TOKEN_RE.match(line, pos)
            if m.lastgroup is not None:
                tokens.append(_Token(m.lastgroup.upper(), m.group(), line_no))
            pos = m.end()
    return tokens


def _num_value(tok):
    m = re.fullmatch(r"(0[xX][0-9A-Fa-f]+|[0-9]+)[uUlL]*", tok.text)
    digits = m.group(1)
    if digits[:2] in ("0x", "0X"):
        value = int(digits, 16)
    elif len(digits) > 1 and digits[0] == "0":
        raise ParseError(tok.line, f"octal literal {tok.text} is not supported")
    else:
        value = int(digits, 10)
    if value > MASK32:
        raise ParseError(tok.line, f"integer constant {tok.text} does not fit in 32 bits")
    return value


def _is_unsupported(tok):
    return (
        tok.text in _POINTER_TOKENS
        or tok.text in ("?", ":")
        or (tok.kind == "OP" and tok.text not in _ALLOWED_OPS)
    )


def _unexpected(tok):
    if tok.text in ("[", "]"):
        return ParseError(tok.line, "arrays are not supported")
    if tok.text in _POINTER_TOKENS:
        return ParseError(
            tok.line, f"pointer arithmetic and dereference are not supported ('{tok.text}')"
        )
    if tok.text in ("?", ":"):
        return ParseError(tok.line, "conditional expressions are not supported")
    if tok.kind == "OP" and tok.text not in _ALLOWED_OPS:
        return ParseError(tok.line, f"operator '{tok.text}' is not supported")
    return ParseError(tok.line, f"unexpected '{tok.text}'")


# Registers that take only a plain assignment, never |= or &=.
_PLAIN_ASSIGN_ONLY = frozenset({"DMA_ADDR", "DMA_CTRL", "WDT_KEY", "WDT_FEED"})


def _check_dma_wdt_value(reg, value, line):
    """Reject a value the RTL cannot take for the DMA and watchdog registers."""
    if reg == "DMA_ADDR" and value > 0xFF:
        raise ParseError(line, f"DMA_ADDR is 8 bits, value {value:#x} is outside 0..255")
    if reg in ("DMA_CTRL", "WDT_FEED") and value > 1:
        raise ParseError(line, f"{reg} is 1 bit, value {value:#x} is outside 0..1")
    if reg == "WDT_KEY" and value > 0xFF:
        raise ParseError(line, f"WDT_KEY is 8 bits, value {value:#x} is outside 0..255")


class _Parser:
    def __init__(self, tokens):
        self._toks = tokens
        self._pos = 0
        # Pointer aliases declared in the current handler: name -> (register, volatile).
        self._aliases = {}

    def _peek(self, offset=0):
        i = self._pos + offset
        return self._toks[i] if i < len(self._toks) else None

    def _peek_text(self, offset=0):
        tok = self._peek(offset)
        return None if tok is None else tok.text

    def _next(self):
        tok = self._toks[self._pos]
        self._pos += 1
        return tok

    def _expect(self, text, line):
        tok = self._peek()
        if tok is None:
            raise ParseError(line, f"expected '{text}' before end of snippet")
        if tok.text == text:
            return self._next()
        if _is_unsupported(tok):
            raise _unexpected(tok)
        raise ParseError(tok.line, f"expected '{text}' but found '{tok.text}'")

    def program(self):
        ops = []
        handler = ""
        handler_line = 0
        while self._peek() is not None:
            tok = self._peek()
            if tok.text == "}":
                if not handler:
                    raise ParseError(tok.line, "'}' without an open handler")
                self._next()
                handler = ""
                self._aliases = {}
            elif tok.text == "void":
                if handler:
                    raise ParseError(tok.line, "nested handlers are not supported")
                handler_line = tok.line
                handler = self._handler_header()
                self._aliases = {}
            elif tok.text == "volatile" or (tok.kind == "ID" and tok.text in _TYPES):
                op = self._decl(handler)
                if op is not None:
                    ops.append(op)
            elif tok.text == "*" and self._is_alias_at(1):
                ops.append(self._alias_assign(handler))
            elif tok.kind == "ID" and tok.text in _LOOP_KEYWORDS:
                raise ParseError(tok.line, f"loops are not supported ('{tok.text}')")
            elif tok.kind == "ID" and tok.text in _CONDITIONAL_KEYWORDS:
                raise ParseError(tok.line, f"conditionals are not supported ('{tok.text}')")
            elif tok.kind == "ID" and tok.text in _OTHER_KEYWORDS:
                raise ParseError(tok.line, f"keyword '{tok.text}' is not supported")
            elif tok.kind == "ID" and tok.text in REGISTERS:
                ops.append(self._assign(handler))
            else:
                raise self._bad_statement(tok)
        if handler:
            raise ParseError(handler_line, f"handler '{handler}' is not closed")
        return ops

    def _handler_header(self):
        void_tok = self._next()
        name = self._peek()
        if name is None or name.kind != "ID":
            raise ParseError(void_tok.line, "expected a handler name after 'void'")
        self._next()
        self._expect("(", void_tok.line)
        self._expect("void", void_tok.line)
        self._expect(")", void_tok.line)
        self._expect("{", void_tok.line)
        return name.text

    def _bad_statement(self, tok):
        if _is_unsupported(tok):
            return _unexpected(tok)
        if tok.kind == "ID":
            if self._peek_text(1) == "(":
                return ParseError(tok.line, f"function calls are not supported ('{tok.text}')")
            return SymbolError(tok.line, f"unknown name '{tok.text}'")
        return ParseError(tok.line, f"unsupported statement starting with '{tok.text}'")

    def _read_decl(self, handler):
        type_tok = self._next()
        name = self._peek()
        if name is not None and name.text == "*":
            raise ParseError(type_tok.line, "pointer declarations are not supported")
        if name is None or name.kind != "ID":
            raise ParseError(type_tok.line, f"expected a variable name after '{type_tok.text}'")
        self._next()
        self._expect("=", type_tok.line)
        if self._peek_text() == "*":
            return self._alias_read(type_tok.line, handler)
        reg_tok = self._peek()
        if reg_tok is not None and reg_tok.kind == "ID" and reg_tok.text not in REGISTERS:
            raise SymbolError(reg_tok.line, f"unknown name '{reg_tok.text}'")
        if reg_tok is None or reg_tok.text not in REGISTERS:
            raise ParseError(type_tok.line, "a local may only be initialized from a register read")
        self._next()
        if self._peek_text() != ";":
            raise ParseError(
                type_tok.line, "a local may only be initialized from a plain register read"
            )
        self._next()
        return Operation(KIND_READ, reg_tok.text, 0, "", type_tok.line, handler)

    def _is_alias_at(self, offset):
        tok = self._peek(offset)
        return tok is not None and tok.kind == "ID" and tok.text in self._aliases

    def _decl(self, handler):
        """Parse a declaration. Returns an Operation for a local read, or None for a pointer alias."""
        first = self._peek()
        volatile = first.text == "volatile"
        offset = 1 if volatile else 0
        star = self._peek(offset + 1)
        if star is not None and star.text == "*":
            self._alias_decl(first.line, volatile, offset)
            return None
        if volatile:
            raise ParseError(
                first.line, "volatile is supported only on peripheral pointer declarations"
            )
        return self._read_decl(handler)

    def _alias_decl(self, line, volatile, offset):
        """Parse `[volatile] uintN_t *NAME = (uintN_t *)ADDR;` where ADDR is a register address."""
        for _ in range(offset):
            self._next()
        type_tok = self._next()
        if type_tok.text not in _ALIAS_TYPES:
            raise ParseError(
                type_tok.line,
                f"pointer type '{type_tok.text}' is not supported, use uint8_t or uint32_t",
            )
        self._expect("*", type_tok.line)
        name = self._peek()
        if name is None or name.kind != "ID":
            raise ParseError(type_tok.line, "expected a pointer name after '*'")
        if name.text in self._aliases or name.text in REGISTERS:
            raise ParseError(name.line, f"name '{name.text}' is already in use")
        self._next()
        self._expect("=", type_tok.line)
        self._expect("(", type_tok.line)
        if self._peek_text() == "volatile":
            self._next()
        cast_type = self._peek()
        if cast_type is None or cast_type.text not in _ALIAS_TYPES:
            raise ParseError(type_tok.line, "a peripheral pointer must be cast to uint8_t * or uint32_t *")
        self._next()
        self._expect("*", type_tok.line)
        self._expect(")", type_tok.line)
        addr = self._peek()
        if addr is None or addr.kind != "NUM":
            raise ParseError(
                type_tok.line,
                "a peripheral pointer must be initialized with a cast of a register address, "
                "for example (uint32_t *)0x40001004",
            )
        self._next()
        value = _num_value(addr)
        try:
            reg = addr_to_name(value)
        except KeyError:
            raise SymbolError(addr.line, f"address 0x{value:08X} is not a register") from None
        if reg == "UART_RDR":
            raise ParseError(
                type_tok.line,
                "pointer aliases to UART_RDR are not supported, because it is read-to-clear",
            )
        self._expect(";", type_tok.line)
        self._aliases[name.text] = (reg, volatile)

    def _alias_read(self, line, handler):
        """Parse the initializer `*ALIAS;` of a local declaration."""
        star = self._next()
        alias = self._peek()
        if alias is None or alias.kind != "ID" or alias.text not in self._aliases:
            raise ParseError(star.line, "pointer arithmetic and dereference are not supported ('*')")
        self._next()
        if self._peek_text() != ";":
            raise ParseError(line, "a local may only be initialized from a plain register read")
        self._next()
        reg, volatile = self._aliases[alias.text]
        return Operation(KIND_READ, reg, 0, "", line, handler, alias.text, volatile)

    def _alias_assign(self, handler):
        """Parse `*ALIAS = ...;`, `*ALIAS |= ...;` or `*ALIAS &= ...;` for a declared alias."""
        star = self._next()
        alias = self._next()
        reg, volatile = self._aliases[alias.text]
        return self._assignment(star.line, reg, handler, alias.text, volatile)

    def _assign(self, handler):
        reg_tok = self._next()
        return self._assignment(reg_tok.line, reg_tok.text, handler, "", True)

    def _assignment(self, line, reg, handler, via, volatile):
        op_tok = self._peek()
        if op_tok is None or op_tok.text not in ("=", "|=", "&="):
            found = "end of snippet" if op_tok is None else f"'{op_tok.text}'"
            raise ParseError(line, f"expected '=', '|=' or '&=' after {reg}, found {found}")
        if reg == "UART_RDR":
            raise ParseError(
                line, "UART_RDR is read-to-clear and cannot be written in this subset"
            )
        if reg == "UART_LOCK" and op_tok.text != "=":
            raise ParseError(line, "UART_LOCK takes only a plain assignment of the unlock key")
        if reg in _PLAIN_ASSIGN_ONLY and op_tok.text != "=":
            raise ParseError(line, f"{reg} takes only a plain assignment, {reg} = ...;")
        self._next()
        value = self._expr(reg)
        self._expect(";", line)
        _check_dma_wdt_value(reg, value, line)
        if op_tok.text == "=":
            return Operation(KIND_WRITE, reg, value, "", line, handler, via, volatile)
        if op_tok.text == "|=":
            return Operation(KIND_RMW, reg, value, MODE_SET, line, handler, via, volatile)
        return Operation(KIND_RMW, reg, (~value) & MASK32, MODE_CLR, line, handler, via, volatile)

    def _expr(self, reg):
        value = self._and_expr(reg)
        while self._peek_text() == "|":
            self._next()
            value |= self._and_expr(reg)
        return value & MASK32

    def _and_expr(self, reg):
        value = self._unary(reg)
        while self._peek_text() == "&":
            self._next()
            value &= self._unary(reg)
        return value & MASK32

    def _unary(self, reg):
        if self._peek_text() == "~":
            self._next()
            return (~self._unary(reg)) & MASK32
        return self._primary(reg)

    def _primary(self, reg):
        tok = self._peek()
        if tok is None:
            raise ParseError(self._toks[-1].line, "expression is incomplete at end of snippet")
        if tok.text == "(":
            self._next()
            first = self._peek()
            if first is not None and first.kind == "NUM" and self._peek_text(1) == "<<":
                return self._shift(reg, tok.line)
            value = self._expr(reg)
            self._expect(")", tok.line)
            return value
        if tok.kind == "NUM":
            self._next()
            return _num_value(tok)
        if tok.kind == "ID":
            return self._name(reg)
        raise _unexpected(tok)

    def _shift(self, reg, line):
        base = _num_value(self._next())
        self._expect("<<", line)
        ref = self._peek()
        if ref is None:
            raise ParseError(line, "expected a bit name or index after '<<'")
        if ref.kind == "NUM":
            self._next()
            index = _num_value(ref)
            if index > 31:
                raise ParseError(ref.line, f"bit index {ref.text} is outside 0..31")
            if reg == "UART_CMD" and index >= REGISTERS[reg]["width"]:
                raise ParseError(
                    ref.line, f"bit index {ref.text} is outside UART_CMD bits 0..{REGISTERS[reg]['width'] - 1}"
                )
        elif ref.kind == "ID":
            self._next()
            try:
                index = bit_name_to_index(reg, ref.text)
            except KeyError:
                raise SymbolError(ref.line, f"unknown bit '{ref.text}' for {reg}") from None
        else:
            raise ParseError(ref.line, f"expected a bit name or index after '<<', found '{ref.text}'")
        self._expect(")", line)
        return (base << index) & MASK32

    def _name(self, reg):
        tok = self._next()
        if self._peek_text() == "(":
            raise ParseError(tok.line, f"function calls are not supported ('{tok.text}')")
        if tok.text in REGISTERS:
            raise ParseError(
                tok.line, "a register read is only allowed as a whole statement, e.g. uint32_t s = UART_ISR;"
            )
        try:
            bit_name_to_index(reg, tok.text)
        except KeyError:
            raise SymbolError(tok.line, f"unknown name '{tok.text}'") from None
        raise ParseError(tok.line, f"bit name '{tok.text}' must be used as (1U << {tok.text})")


def parse(snippet):
    """Parse a C-subset snippet into a list of Operation.

    Raises ParseError for unsupported constructs and SymbolError for unknown
    register or bit names. Both carry the 1-based line in .line.
    """
    return _Parser(_tokenize(snippet)).program()


def _strip_comments(raw):
    return re.sub(r"/\*.*?\*/", " ", raw).split("//", 1)[0]


def _reject_message(code):
    if RDR_WRITE.search(code):
        return "UART_RDR is read-to-clear and cannot be written"
    if ISR_WRITE.search(code) and re.search(r"\bRX_READY\b", code):
        return (
            "RX_READY is read-only and cannot be written; "
            "writable bits are TX_DONE, PARITY_ERR and OVERRUN_ERR"
        )
    if ISR_WRITE.search(code):
        return (
            "UART_ISR write is not an accepted form: use UART_ISR = (1U << NAME);, "
            "UART_ISR |= (1U << NAME); or UART_ISR &= ~(1U << NAME); "
            "with NAME TX_DONE, PARITY_ERR or OVERRUN_ERR"
        )
    if REG_DECL_OTHER.search(code):
        return (
            "a register read must be declared as uint8_t or uint32_t, "
            "for example uint8_t d = UART_RDR;"
        )
    if re.search(r"\bUART_LOCK\b", code):
        return "UART_LOCK accepts only the unlock key, written as UART_LOCK = 0xA5U;"
    if re.search(r"\bUART_CTRL\b", code):
        return "UART_CTRL accepts only UART_CTRL = (1U << ENABLE); after UART_LOCK = 0xA5U;"
    if re.search(r"\bUART_CMD\b", code):
        return (
            "UART_CMD accepts only UART_CMD = (1U << BIT);, UART_CMD |= (1U << BIT);, "
            "UART_CMD &= ~(1U << BIT); with BIT FLUSH or 0..7, UART_CMD = 0U;, "
            "and reads as uint8_t or uint32_t declarations"
        )
    if re.search(r"\b(DMA_ADDR|DMA_CTRL)\b", code):
        return (
            "DMA_ADDR accepts only DMA_ADDR = <0..255>;, and DMA_CTRL accepts only "
            "DMA_CTRL = (1U << ENABLE); or DMA_CTRL = 0U;. Reads and |= or &= are not supported"
        )
    if re.search(r"\b(WDT_KEY|WDT_FEED)\b", code):
        return (
            "WDT_KEY accepts only WDT_KEY = <0..255>;, and WDT_FEED accepts only "
            "WDT_FEED = (1U << KICK);. Reads and |= or &= are not supported"
        )
    return "statement does not match an accepted form"


def _names_on_line(code):
    """Return the register names a line names, by name or by a register address literal."""
    names = [m.group(1) for m in REG_NAME.finditer(code)]
    for m in ADDR_LITERAL.finditer(code):
        try:
            names.append(addr_to_name(int(m.group(0), 16)))
        except KeyError:
            pass
    return names


def _scan_lines(lines):
    inside = False
    open_line = 0
    has_handler = False
    errors = []
    used = set()
    both_reported = False
    for n, raw in enumerate(lines, start=1):
        code = _strip_comments(raw).strip()
        if not code:
            continue
        if "/*" in code or "*/" in code:
            errors.append((n, BLOCK_COMMENT))
            continue
        if inside:
            for name in _names_on_line(code):
                used.add(name)
                if not both_reported and not any(used <= s for s in ALLOWED_REGISTER_SETS):
                    errors.append((n, BOTH_REGISTERS))
                    both_reported = True
        if HANDLER_EMPTY.fullmatch(code):
            has_handler = True
            if inside:
                errors.append((n, NESTED))
            continue
        if HANDLER_OPEN.fullmatch(code):
            if inside:
                errors.append((n, NESTED))
            inside = True
            open_line = n
            has_handler = True
            continue
        if code == "}":
            if inside:
                inside = False
            else:
                errors.append((n, STRAY_BRACE))
            continue
        if re.match(r"void\b", code):
            has_handler = True
            errors.append((n, HEADER_FORM))
            continue
        if not inside:
            errors.append((n, OUTSIDE))
            continue
        accepted = (
            FORM_ASSIGN, FORM_OR, FORM_AND, FORM_DECL, FORM_LOCK_KEY, FORM_CTRL_SET,
            FORM_ALIAS_DECL, FORM_ALIAS_READ, FORM_ALIAS_ASSIGN, FORM_ALIAS_OR, FORM_ALIAS_AND,
            FORM_CMD_WRITE, FORM_CMD_OR, FORM_CMD_AND,
            FORM_DMA_ADDR, FORM_DMA_CTRL, FORM_WDT_KEY, FORM_WDT_FEED,
        )
        if any(p.fullmatch(code) for p in accepted):
            continue
        errors.append((n, _reject_message(code)))
    if inside:
        errors.append((open_line, NOT_CLOSED))
    return has_handler, errors


def _safe_line(value):
    if isinstance(value, int) and not isinstance(value, bool) and value >= 1:
        return value
    return 1


def parse_user_snippet(snippet: str) -> list[Operation]:
    """Return parse(snippet) unchanged, or raise ParseError with a 1-based line."""
    candidates = []

    # Step 1, parse.
    try:
        ops = parse(snippet)
    except ParseError as e:
        candidates.append((_safe_line(e.line), 0, e.message))
        ops = None

    # Step 2, line scan. splitlines() matches _tokenize so line numbers agree.
    has_handler, scan_errors = _scan_lines(snippet.splitlines())
    for line, message in scan_errors:
        candidates.append((_safe_line(line), 2, message))

    # Step 3, no handler.
    if not has_handler:
        candidates.append((1, 1, NO_HANDLER))

    # Step 5, choose the earliest line; ties go to the lower priority.
    if candidates:
        line, _, message = min(candidates, key=lambda c: (c[0], c[1]))
        raise ParseError(line, message)
    return ops
