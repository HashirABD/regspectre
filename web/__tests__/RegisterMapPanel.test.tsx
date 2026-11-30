import { describe, it, expect, afterEach, beforeEach, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { RegisterMapPanel } from "../components/RegisterMapPanel";
import { fetchRegMap, postRegMapImport } from "../lib/api";
import { REGMAP_OFFLINE } from "../lib/messages";
import type { RawResponse } from "../lib/regmap";

vi.mock("../lib/api", () => ({
  fetchRegMap: vi.fn(),
  postRegMapImport: vi.fn(),
}));

const ACTIVE_MAP = {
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
const IMPORTED_MAP = {
  registers: [
    {
      name: "DEMO",
      addr: 0x40001000,
      width: 8,
      bits: [
        { index: 0, name: "EVT", access: "W1C" },
        { index: 1, name: "KICK", access: "WO" },
      ],
    },
  ],
};

function ok(body: unknown): RawResponse {
  return { status: 200, text: JSON.stringify(body) };
}

function rdlError(line: number, message: string): RawResponse {
  return { status: 422, text: JSON.stringify({ error: "rdl_error", line, message }) };
}

// A promise the test resolves by hand, to control the order of replies.
function deferred<T>() {
  let resolve: (value: T) => void = () => undefined;
  const promise = new Promise<T>((res) => {
    resolve = res;
  });
  return { promise, resolve };
}

beforeEach(() => {
  vi.mocked(fetchRegMap).mockResolvedValue(ok(ACTIVE_MAP));
  vi.mocked(postRegMapImport).mockResolvedValue(ok(IMPORTED_MAP));
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

function editor(): HTMLTextAreaElement {
  return screen.getByLabelText("SystemRDL source") as HTMLTextAreaElement;
}

describe("RegisterMapPanel active map", () => {
  it("shows the register and its bit access types from GET /api/regmap", async () => {
    render(<RegisterMapPanel debounceMs={0} />);
    const table = await screen.findByRole("table", { name: "Active register map" });
    expect(within(table).getByText("UART_ISR")).toBeTruthy();
    expect(within(table).getByText("0x40001004")).toBeTruthy();
    expect(within(table).getByText("TX_DONE")).toBeTruthy();
    expect(within(table).getByText("W1C")).toBeTruthy();
    expect(within(table).getByText("RO")).toBeTruthy();
  });

  it("says the backend is unreachable and disables the import when no answer arrives", async () => {
    vi.mocked(fetchRegMap).mockResolvedValue(null);
    render(<RegisterMapPanel debounceMs={0} />);
    expect(await screen.findByText(REGMAP_OFFLINE)).toBeTruthy();
    expect(screen.queryByRole("table", { name: "Active register map" })).toBeNull();
    expect(editor().disabled).toBe(true);
  });

  it("says the map could not be loaded when the backend returns an error", async () => {
    vi.mocked(fetchRegMap).mockResolvedValue({ status: 500, text: "{}" });
    render(<RegisterMapPanel debounceMs={0} />);
    expect(await screen.findByText("The register map could not be loaded from the backend.")).toBeTruthy();
  });
});

describe("RegisterMapPanel import", () => {
  it("sends nothing for empty text", async () => {
    render(<RegisterMapPanel debounceMs={0} />);
    await screen.findByRole("table", { name: "Active register map" });
    fireEvent.change(editor(), { target: { value: "   " } });
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(postRegMapImport).not.toHaveBeenCalled();
  });

  it("parses pasted RDL and shows the imported registers", async () => {
    render(<RegisterMapPanel debounceMs={0} />);
    await screen.findByRole("table", { name: "Active register map" });
    fireEvent.change(editor(), { target: { value: "addrmap demo {};" } });
    expect(await screen.findByText("Parsed 1 register.")).toBeTruthy();
    const imported = screen.getByRole("table", { name: "Imported register map" });
    expect(within(imported).getByText("DEMO")).toBeTruthy();
    expect(within(imported).getByText("KICK")).toBeTruthy();
    expect(within(imported).getByText("WO")).toBeTruthy();
    expect(screen.getByText(/inspection only/)).toBeTruthy();
  });

  it("names the line and message of a parse error in an alert", async () => {
    vi.mocked(postRegMapImport).mockResolvedValue(rdlError(8, "unsupported sw value 'q'"));
    render(<RegisterMapPanel debounceMs={0} />);
    await screen.findByRole("table", { name: "Active register map" });
    fireEvent.change(editor(), { target: { value: "bad" } });
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe("Line 8: unsupported sw value 'q'");
    expect(screen.queryByRole("table", { name: "Imported register map" })).toBeNull();
  });

  it("ignores a reply to an older edit that arrives after a newer one", async () => {
    const slow = deferred<RawResponse | null>();
    vi.mocked(postRegMapImport)
      .mockImplementationOnce(() => slow.promise)
      .mockResolvedValueOnce(ok(IMPORTED_MAP));
    render(<RegisterMapPanel debounceMs={0} />);
    await screen.findByRole("table", { name: "Active register map" });

    fireEvent.change(editor(), { target: { value: "first" } });
    await waitFor(() => expect(postRegMapImport).toHaveBeenCalledTimes(1));
    fireEvent.change(editor(), { target: { value: "second" } });
    expect(await screen.findByRole("table", { name: "Imported register map" })).toBeTruthy();

    slow.resolve(rdlError(1, "stale"));
    await new Promise((resolve) => setTimeout(resolve, 10));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.getByRole("table", { name: "Imported register map" })).toBeTruthy();
  });
});
