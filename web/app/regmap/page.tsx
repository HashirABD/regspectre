"use client";

import { useEffect, useState } from "react";
import "../register-map.css";
import "../register-map-table.css";
import "../regmap.css";
import { RegisterMapPanel } from "../../components/RegisterMapPanel";
import { StatusBar, type ConnectionState } from "../../components/StatusBar";
import { startStatusPoller } from "../../lib/poller";

// The register map page. It shows the active map and an inspection-only import of pasted SystemRDL.
export default function RegisterMapPage() {
  const [connection, setConnection] = useState<ConnectionState>("checking");

  useEffect(
    () =>
      startStatusPoller((outcome) =>
        setConnection(outcome.kind === "unreachable" ? "offline" : "live"),
      ),
    [],
  );

  return (
    <main className="regmap-page">
      <StatusBar connection={connection} current="regmap" />
      <RegisterMapPanel />
    </main>
  );
}
