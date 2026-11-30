"""Pure rules for GET /api/regmap and POST /api/regmap/import.

This module imports no web framework. It parses RDL text with engine/rdl_parser.py and
converts the result to JSON. The imported map is for inspection only. Replays keep using
the register map in engine/regmap.py, which is built from rtl/uart_ctrl.rdl.
"""

import json
import re

from backend.validation import ErrorReply
from engine.regmap import REGISTERS, UART_BASE_ADDR
from engine.rdl_parser import parse_rdl

# Limit on the RDL text, in UTF-8 bytes.
MAX_RDL_BYTES = 16384
# Limit on the whole JSON request body. A JSON string can spend up to six bytes per character
# (a \uXXXX escape), so the body can be up to six times the text limit plus room for the envelope.
MAX_RAW_RDL_BYTES = 6 * MAX_RDL_BYTES + 64
MAX_MESSAGE_CHARS = 500
RDL_ERROR = "rdl_error"

_NOT_PARSED = object()
_LINE_PREFIX = re.compile(r"line (\d+): (.*)", re.DOTALL)


def schema_to_json(schema):
    """Return {"registers": [...]} for a schema from engine/rdl_parser.py or engine/regmap.py.

    Each register has name, addr, width and bits. Each bit has index, name and access,
    and bits are listed by index. The output is new lists and dicts, so the schema is not changed.
    """
    registers = []
    for name, reg in schema.items():
        bits = [
            {"index": index, "name": bit_name, "access": access}
            for index, (bit_name, access) in sorted(reg["bits"].items())
        ]
        registers.append({"name": name, "addr": reg["addr"], "width": reg["width"], "bits": bits})
    return {"registers": registers}


def active_regmap():
    """Return the active register map: the map the replays use, built from rtl/uart_ctrl.rdl at import time."""
    return schema_to_json(REGISTERS)


def _one_line(text):
    return text.replace("\r", " ").replace("\n", " ")[:MAX_MESSAGE_CHARS]


def _split_error(message):
    """Split the parser's "line N: text" message into (line, text). The text is cut to MAX_MESSAGE_CHARS."""
    match = _LINE_PREFIX.fullmatch(message)
    if match is None:
        return 1, _one_line(message)
    return int(match.group(1)), _one_line(match.group(2))


def validate_import_request(raw: bytes):
    """Check the request body. Returns the RDL text, or an ErrorReply.

    The raw body is checked for size before it is parsed as JSON. The body must then be a
    JSON object with exactly one key, "rdl", holding a string whose UTF-8 form is at most
    MAX_RDL_BYTES bytes.
    """
    if len(raw) > MAX_RAW_RDL_BYTES:
        return ErrorReply(400, {"error": "too_large"})

    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        obj = _NOT_PARSED

    if not isinstance(obj, dict) or set(obj) != {"rdl"} or not isinstance(obj["rdl"], str):
        return ErrorReply(400, {"error": "invalid_request"})

    text = obj["rdl"]
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        return ErrorReply(400, {"error": "invalid_request"})
    if size > MAX_RDL_BYTES:
        return ErrorReply(400, {"error": "too_large"})
    return text


def import_rdl(text: str):
    """Parse RDL text. Returns the JSON register map, or a 422 ErrorReply with the line and message.

    A parse that fails with ValueError, or that runs too deep and raises RecursionError, is a
    422 rdl_error. Neither one is allowed to become a 500.
    """
    try:
        schema = parse_rdl(text, base_addr=UART_BASE_ADDR)
    except (ValueError, RecursionError) as exc:
        line, message = _split_error(str(exc))
        return ErrorReply(422, {"error": RDL_ERROR, "line": line, "message": message})
    return schema_to_json(schema)
