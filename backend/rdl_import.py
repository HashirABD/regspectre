"""Pure rules for GET /api/regmap and POST /api/regmap/import.

This module imports no web framework. It parses RDL text with engine/rdl_parser.py and
converts the result to JSON. The imported map is for inspection only. Replays keep using
the register map in engine/regmap.py, which is built from rtl/uart_ctrl.rdl.
"""

import json
import re

from backend.validation import ErrorReply
from engine.regmap import RDL_PATH, UART_BASE_ADDR
from engine.rdl_parser import load_rdl_file, parse_rdl

MAX_RDL_BYTES = 16384
RDL_ERROR = "rdl_error"

_NOT_PARSED = object()
_LINE_PREFIX = re.compile(r"line (\d+): (.*)", re.DOTALL)


def schema_to_json(schema):
    """Return {"registers": [...]} for a schema from engine/rdl_parser.py.

    Each register has name, addr, width and bits. Each bit has index, name and access,
    and bits are listed by index.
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
    """Parse rtl/uart_ctrl.rdl with engine/rdl_parser.py and return the JSON register map."""
    return schema_to_json(load_rdl_file(RDL_PATH, base_addr=UART_BASE_ADDR))


def _split_error(message):
    """Split the parser's "line N: text" message into (line, text)."""
    match = _LINE_PREFIX.fullmatch(message)
    if match is None:
        return 1, message.replace("\r", " ").replace("\n", " ")
    return int(match.group(1)), match.group(2).replace("\r", " ").replace("\n", " ")


def validate_import_request(raw: bytes):
    """Check the request body. Returns the RDL text, or an ErrorReply.

    The body must be a JSON object with exactly one key, "rdl", holding a string.
    """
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
    """Parse RDL text. Returns the JSON register map, or a 422 ErrorReply with the line and message."""
    try:
        schema = parse_rdl(text, base_addr=UART_BASE_ADDR)
    except ValueError as exc:
        line, message = _split_error(str(exc))
        return ErrorReply(422, {"error": RDL_ERROR, "line": line, "message": message})
    return schema_to_json(schema)
