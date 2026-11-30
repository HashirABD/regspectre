import { describe, it, expect } from "vitest";
import {
  accessBadgeClass,
  addressText,
  importFromResponse,
  parseRegMapText,
  readRegMap,
} from "../lib/regmap";

const VALID_MAP = {
  registers: [
    {
      name: "UART_ISR",
      addr: 0x40001004,
      width: 4,
      bits: [
        { index: 0, name: "TX_DONE", access: "W1C" },
        { index: 1, name: "RX_READY", access: "RO" },
      ],
    },
  ],
};
const VALID_TEXT = JSON.stringify(VALID_MAP);
const RDL_ERROR_TEXT = JSON.stringify({ error: "rdl_error", line: 8, message: "unsupported sw value 'q'" });

function withRegister(patch: Record<string, unknown>): string {
  return JSON.stringify({ registers: [{ ...VALID_MAP.registers[0], ...patch }] });
}

function withBit(patch: Record<string, unknown>): string {
  const bit = { ...VALID_MAP.registers[0].bits[0], ...patch };
  return JSON.stringify({ registers: [{ ...VALID_MAP.registers[0], bits: [bit] }] });
}

describe("parseRegMapText", () => {
  it("accepts the exact map shape and returns it", () => {
    expect(parseRegMapText(VALID_TEXT)).toStrictEqual({ ok: true, value: VALID_MAP });
  });

  it("accepts every access type the backend can return", () => {
    const bits = ["W1C", "RO", "RTC", "RW", "WO", "RSVD"].map((access, index) => ({ index, name: `B${index}`, access }));
    const text = JSON.stringify({ registers: [{ name: "R", addr: 0, width: 8, bits }] });
    expect(parseRegMapText(text).ok).toBe(true);
  });

  it("accepts an empty register list", () => {
    expect(parseRegMapText('{"registers": []}')).toStrictEqual({ ok: true, value: { registers: [] } });
  });

  it("rejects an access type outside the six known ones", () => {
    expect(parseRegMapText(withBit({ access: "XX" }))).toStrictEqual({ ok: false });
  });

  it("rejects a bit index at or above the register width", () => {
    expect(parseRegMapText(withBit({ index: 4 }))).toStrictEqual({ ok: false });
  });

  it("rejects a negative bit index and a fractional one", () => {
    expect(parseRegMapText(withBit({ index: -1 }))).toStrictEqual({ ok: false });
    expect(parseRegMapText(withBit({ index: 1.5 }))).toStrictEqual({ ok: false });
  });

  it("rejects an address outside 32 bits", () => {
    expect(parseRegMapText(withRegister({ addr: 0x1_0000_0000 }))).toStrictEqual({ ok: false });
    expect(parseRegMapText(withRegister({ addr: -4 }))).toStrictEqual({ ok: false });
  });

  it("rejects a width of 0 or above 32", () => {
    expect(parseRegMapText(withRegister({ width: 0 }))).toStrictEqual({ ok: false });
    expect(parseRegMapText(withRegister({ width: 33 }))).toStrictEqual({ ok: false });
  });

  it("rejects an extra key on a register or a bit", () => {
    expect(parseRegMapText(withRegister({ extra: 1 }))).toStrictEqual({ ok: false });
    expect(parseRegMapText(withBit({ extra: 1 }))).toStrictEqual({ ok: false });
  });

  it("rejects a body without the registers key, a non-array registers value, and non-JSON", () => {
    expect(parseRegMapText("{}")).toStrictEqual({ ok: false });
    expect(parseRegMapText('{"registers": {}}')).toStrictEqual({ ok: false });
    expect(parseRegMapText("not json")).toStrictEqual({ ok: false });
  });
});

describe("readRegMap", () => {
  it("returns offline when there was no HTTP answer", () => {
    expect(readRegMap(null)).toStrictEqual({ kind: "offline" });
  });

  it("returns the map for a 200 response with a valid body", () => {
    expect(readRegMap({ status: 200, text: VALID_TEXT })).toStrictEqual({ kind: "ok", map: VALID_MAP });
  });

  it("returns failed for a non-200 status or an unreadable 200 body", () => {
    expect(readRegMap({ status: 500, text: VALID_TEXT })).toStrictEqual({ kind: "failed" });
    expect(readRegMap({ status: 200, text: "{}" })).toStrictEqual({ kind: "failed" });
  });
});

describe("importFromResponse", () => {
  it("returns offline when there was no HTTP answer", () => {
    expect(importFromResponse(null)).toStrictEqual({ kind: "offline" });
  });

  it("returns the map for a 200 response", () => {
    expect(importFromResponse({ status: 200, text: VALID_TEXT })).toStrictEqual({ kind: "ok", map: VALID_MAP });
  });

  it("returns the line and message for a 422 rdl_error", () => {
    expect(importFromResponse({ status: 422, text: RDL_ERROR_TEXT })).toStrictEqual({
      kind: "rdl_error",
      line: 8,
      message: "unsupported sw value 'q'",
    });
  });

  it("flattens newlines in the message of a 422 rdl_error", () => {
    const text = JSON.stringify({ error: "rdl_error", line: 2, message: "first\nsecond\r\nthird" });
    expect(importFromResponse({ status: 422, text })).toStrictEqual({
      kind: "rdl_error",
      line: 2,
      message: "first second third",
    });
  });

  it("treats a 422 without a usable line as an unreadable response", () => {
    const zeroLine = JSON.stringify({ error: "rdl_error", line: 0, message: "x" });
    const noError = JSON.stringify({ error: "parser_error", line: 2, message: "x" });
    expect(importFromResponse({ status: 422, text: zeroLine })).toStrictEqual({ kind: "cannot_read" });
    expect(importFromResponse({ status: 422, text: noError })).toStrictEqual({ kind: "cannot_read" });
    expect(importFromResponse({ status: 422, text: "oops" })).toStrictEqual({ kind: "cannot_read" });
  });

  it("maps 400 too_large and other 400 bodies", () => {
    expect(importFromResponse({ status: 400, text: '{"error":"too_large"}' })).toStrictEqual({ kind: "too_large" });
    expect(importFromResponse({ status: 400, text: '{"error":"invalid_request"}' })).toStrictEqual({ kind: "rejected" });
  });

  it("returns unexpected_status for any other status", () => {
    expect(importFromResponse({ status: 500, text: "{}" })).toStrictEqual({ kind: "unexpected_status", status: 500 });
  });

  it("returns cannot_read for a 200 body that is not a register map", () => {
    expect(importFromResponse({ status: 200, text: "[]" })).toStrictEqual({ kind: "cannot_read" });
  });
});

describe("display helpers", () => {
  it("formats an address as 0x and eight hex digits", () => {
    expect(addressText(0x40001004)).toBe("0x40001004");
    expect(addressText(0x14)).toBe("0x00000014");
  });

  it("gives each access type its own badge class", () => {
    expect(accessBadgeClass("W1C")).toBe("badge-access badge-w1c");
    expect(accessBadgeClass("RSVD")).toBe("badge-access badge-rsvd");
    expect(accessBadgeClass("WO")).toBe("badge-access badge-wo");
  });
});
