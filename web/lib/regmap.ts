import type { Result } from "./types";

// Register map shapes returned by GET /api/regmap and POST /api/regmap/import (backend/rdl_import.py).
export type RegMapAccess = "W1C" | "RO" | "RTC" | "RW" | "WO" | "RSVD";
export type RegMapBit = { index: number; name: string; access: RegMapAccess };
export type RegMapRegister = { name: string; addr: number; width: number; bits: RegMapBit[] };
export type RegMap = { registers: RegMapRegister[] };

// A status and body from a backend request. A null response means the request did not get an HTTP answer.
export type RawResponse = { status: number; text: string };

// The active map shown on the register map page. "offline" means the backend did not answer.
export type RegMapLoad = { kind: "ok"; map: RegMap } | { kind: "offline" } | { kind: "failed" };

// The outcome of an import. rdl_error carries the 1-based line and the parser message.
export type RegMapImportOutcome =
  | { kind: "ok"; map: RegMap }
  | { kind: "rdl_error"; line: number; message: string }
  | { kind: "too_large" }
  | { kind: "rejected" }
  | { kind: "cannot_read" }
  | { kind: "unexpected_status"; status: number }
  | { kind: "offline" };

const ACCESS_VALUES: readonly string[] = ["W1C", "RO", "RTC", "RW", "WO", "RSVD"];
const MAX_ADDR = 0xffffffff;
const MAX_WIDTH = 32;
const MAX_MESSAGE_CHARS = 300;

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

// True when the object has exactly the given keys and no others.
function hasExactKeys(obj: Record<string, unknown>, keys: readonly string[]): boolean {
  const own = Object.keys(obj);
  return own.length === keys.length && keys.every((key) => Object.prototype.hasOwnProperty.call(obj, key));
}

function isInteger(value: unknown, min: number, max: number): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= min && value <= max;
}

function parseJson(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return undefined;
  }
}

function oneLine(text: string): string {
  return Array.from(text.replace(/\r\n|\r|\n/g, " ")).slice(0, MAX_MESSAGE_CHARS).join("");
}

function parseBit(value: unknown, width: number): RegMapBit | null {
  if (!isPlainObject(value) || !hasExactKeys(value, ["index", "name", "access"])) {
    return null;
  }
  const { index, name, access } = value;
  if (!isInteger(index, 0, width - 1) || typeof name !== "string") {
    return null;
  }
  if (typeof access !== "string" || !ACCESS_VALUES.includes(access)) {
    return null;
  }
  return { index, name, access: access as RegMapAccess };
}

function parseRegister(value: unknown): RegMapRegister | null {
  if (!isPlainObject(value) || !hasExactKeys(value, ["name", "addr", "width", "bits"])) {
    return null;
  }
  const { name, addr, width, bits } = value;
  if (typeof name !== "string" || !isInteger(addr, 0, MAX_ADDR) || !isInteger(width, 1, MAX_WIDTH)) {
    return null;
  }
  if (!Array.isArray(bits)) {
    return null;
  }
  const parsedBits: RegMapBit[] = [];
  for (const item of bits) {
    const bit = parseBit(item, width);
    if (bit === null) {
      return null;
    }
    parsedBits.push(bit);
  }
  return { name, addr, width, bits: parsedBits };
}

// Reads a register map body. Only the exact shape is accepted, so a bad field fails the whole map.
export function parseRegMapText(text: string): Result<RegMap> {
  const body = parseJson(text);
  if (!isPlainObject(body) || !hasExactKeys(body, ["registers"]) || !Array.isArray(body.registers)) {
    return { ok: false };
  }
  const registers: RegMapRegister[] = [];
  for (const item of body.registers) {
    const reg = parseRegister(item);
    if (reg === null) {
      return { ok: false };
    }
    registers.push(reg);
  }
  return { ok: true, value: { registers } };
}

// Maps the GET /api/regmap response (or a missing response) to the page state.
export function readRegMap(response: RawResponse | null): RegMapLoad {
  if (response === null) {
    return { kind: "offline" };
  }
  if (response.status !== 200) {
    return { kind: "failed" };
  }
  const parsed = parseRegMapText(response.text);
  return parsed.ok ? { kind: "ok", map: parsed.value } : { kind: "failed" };
}

// Maps the POST /api/regmap/import response to an outcome. A 422 with rdl_error carries line and message.
export function importFromResponse(response: RawResponse | null): RegMapImportOutcome {
  if (response === null) {
    return { kind: "offline" };
  }
  const { status, text } = response;
  const body = parseJson(text);
  if (status === 200) {
    const parsed = parseRegMapText(text);
    return parsed.ok ? { kind: "ok", map: parsed.value } : { kind: "cannot_read" };
  }
  if (status === 422) {
    if (
      isPlainObject(body) &&
      hasExactKeys(body, ["error", "line", "message"]) &&
      body.error === "rdl_error" &&
      isInteger(body.line, 1, Number.POSITIVE_INFINITY) &&
      typeof body.message === "string"
    ) {
      return { kind: "rdl_error", line: body.line, message: oneLine(body.message) };
    }
    return { kind: "cannot_read" };
  }
  if (status === 400) {
    if (isPlainObject(body) && body.error === "too_large") {
      return { kind: "too_large" };
    }
    return { kind: "rejected" };
  }
  return { kind: "unexpected_status", status };
}

// Address text as 0x and eight hex digits, matching the 32-bit bus address.
export function addressText(addr: number): string {
  return "0x" + addr.toString(16).toUpperCase().padStart(8, "0");
}

// CSS class for an access badge. Each access type has its own colour.
export function accessBadgeClass(access: RegMapAccess): string {
  return "badge-access badge-" + access.toLowerCase();
}
