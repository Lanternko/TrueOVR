import { createRoot } from "react-dom/client";
import App from "./App";
import { startApp } from "./lib/pwa";
import "./styles/main.css";
import "./styles/identity.css";
createRoot(document.getElementById("root")!).render(<App />);
if (import.meta.env.PROD) startApp();
