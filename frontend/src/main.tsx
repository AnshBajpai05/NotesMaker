import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { registerSW } from "virtual:pwa-register";
import App from "./App";
import { ToastProvider } from "./components/ui";
import { MeProvider } from "./lib/me";
import "./index.css";

registerSW({ immediate: true });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <BrowserRouter>
      <MeProvider>
        <ToastProvider>
          <App />
        </ToastProvider>
      </MeProvider>
    </BrowserRouter>
  </StrictMode>,
);
