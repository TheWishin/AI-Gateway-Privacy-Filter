import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { applyLook } from "./look";
import "./styles/tokens.css";
import "./styles/base.css";

// Pick the desktop look before the first render so the first paint already matches.
applyLook();

const container = document.getElementById("root");
if (container === null) {
  throw new Error("root element missing");
}
createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
