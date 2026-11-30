import { useEffect, useRef, useState } from "react";
import { fetchRegMap, postRegMapImport } from "../lib/api";
import {
  CANNOT_READ,
  LINE_PREFIX,
  REGMAP_ACTIVE_NOTE,
  REGMAP_EMPTY_HINT,
  REGMAP_FAILED,
  REGMAP_IMPORT_NOTE,
  REGMAP_OFFLINE,
  REGMAP_PARSING,
  REGMAP_REJECTED,
  REGMAP_TOO_LARGE,
} from "../lib/messages";
import { accessBadgeClass, addressText, importFromResponse, readRegMap } from "../lib/regmap";
import type { RegMap, RegMapImportOutcome, RegMapLoad } from "../lib/regmap";

// Pasted text is parsed this long after the last edit, so the backend is not called on every keystroke.
export const IMPORT_DEBOUNCE_MS = 400;

type ImportState = { kind: "idle" } | { kind: "parsing" } | { kind: "done"; outcome: RegMapImportOutcome };

function registerCountText(count: number): string {
  return count === 1 ? "Parsed 1 register." : `Parsed ${count} registers.`;
}

// The status line under the textarea. It names the line and message of a parse error.
function importStatus(state: ImportState): { text: string; role: "status" | "alert" } | null {
  if (state.kind === "idle") {
    return null;
  }
  if (state.kind === "parsing") {
    return { text: REGMAP_PARSING + "...", role: "status" };
  }
  const outcome = state.outcome;
  switch (outcome.kind) {
    case "ok":
      return { text: registerCountText(outcome.map.registers.length), role: "status" };
    case "rdl_error":
      return { text: `${LINE_PREFIX}${outcome.line}: ${outcome.message}`, role: "alert" };
    case "too_large":
      return { text: REGMAP_TOO_LARGE, role: "alert" };
    case "rejected":
      return { text: REGMAP_REJECTED, role: "alert" };
    case "cannot_read":
      return { text: CANNOT_READ, role: "alert" };
    case "unexpected_status":
      return { text: `The backend returned an unexpected status ${outcome.status}.`, role: "alert" };
    case "offline":
      return { text: REGMAP_OFFLINE, role: "alert" };
  }
}

// One row per bit. Register name, address and width span the rows of their register.
export function RegMapTable(props: { map: RegMap; label: string }) {
  const { map, label } = props;
  if (map.registers.length === 0) {
    return <p className="regmap-empty">No registers are defined in this map.</p>;
  }
  return (
    <table className="register-map regmap-table" aria-label={label}>
      <thead>
        <tr>
          <th scope="col">Register</th>
          <th scope="col">Address</th>
          <th scope="col">Width</th>
          <th scope="col">Bit</th>
          <th scope="col">Field</th>
          <th scope="col">Access</th>
        </tr>
      </thead>
      <tbody>
        {map.registers.flatMap((reg) =>
          reg.bits.map((bit, row) => (
            <tr key={`${reg.name}-${bit.index}`}>
              {row === 0 ? (
                <>
                  <td className="mono" rowSpan={reg.bits.length}>
                    {reg.name}
                  </td>
                  <td className="mono" rowSpan={reg.bits.length}>
                    {addressText(reg.addr)}
                  </td>
                  <td rowSpan={reg.bits.length}>{reg.width}</td>
                </>
              ) : null}
              <td className="mono">{bit.index}</td>
              <td className="mono">{bit.name}</td>
              <td>
                <span className={accessBadgeClass(bit.access)}>{bit.access}</span>
              </td>
            </tr>
          )),
        )}
      </tbody>
    </table>
  );
}

export function RegisterMapPanel(props: { debounceMs?: number }) {
  const debounceMs = props.debounceMs ?? IMPORT_DEBOUNCE_MS;
  const [active, setActive] = useState<RegMapLoad | null>(null);
  const [text, setText] = useState("");
  const [importState, setImportState] = useState<ImportState>({ kind: "idle" });
  // Each edit gets a new id. A response is shown only when its id is still the latest, so an old reply cannot overwrite a newer one.
  const latest = useRef(0);

  useEffect(() => {
    let cancelled = false;
    void fetchRegMap().then((response) => {
      if (!cancelled) {
        setActive(readRegMap(response));
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    latest.current += 1;
    const id = latest.current;
    if (text.trim() === "") {
      setImportState({ kind: "idle" });
      return;
    }
    setImportState({ kind: "parsing" });
    const timer = setTimeout(() => {
      void postRegMapImport(text).then((response) => {
        if (id === latest.current) {
          setImportState({ kind: "done", outcome: importFromResponse(response) });
        }
      });
    }, debounceMs);
    return () => clearTimeout(timer);
  }, [text, debounceMs]);

  const offline = active !== null && active.kind === "offline";
  const status = importStatus(importState);
  const imported = importState.kind === "done" && importState.outcome.kind === "ok" ? importState.outcome.map : null;

  return (
    <section className="regmap-panel" aria-label="Register map panel">
      <h2 className="regmap-heading">Active register map</h2>
      {active === null ? <p role="status">Loading the register map.</p> : null}
      {active !== null && active.kind === "offline" ? <p role="status">{REGMAP_OFFLINE}</p> : null}
      {active !== null && active.kind === "failed" ? <p role="status">{REGMAP_FAILED}</p> : null}
      {active !== null && active.kind === "ok" ? (
        <>
          <p className="regmap-note">{REGMAP_ACTIVE_NOTE}</p>
          <RegMapTable map={active.map} label="Active register map" />
        </>
      ) : null}

      <h2 className="regmap-heading">Import SystemRDL</h2>
      <textarea
        className="regmap-input"
        aria-label="SystemRDL source"
        value={text}
        onChange={(event) => setText(event.target.value)}
        disabled={offline}
        spellCheck={false}
        rows={12}
      />
      {text.trim() === "" ? <p className="regmap-note">{REGMAP_EMPTY_HINT}</p> : null}
      {status !== null ? (
        <p role={status.role} className={status.role === "alert" ? "regmap-error" : "regmap-note"}>
          {status.text}
        </p>
      ) : null}
      {imported !== null ? (
        <>
          <p className="regmap-note">{REGMAP_IMPORT_NOTE}</p>
          <RegMapTable map={imported} label="Imported register map" />
        </>
      ) : null}
    </section>
  );
}
