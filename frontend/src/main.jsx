/** Loads the fonts and styles and starts the application. */
import { createRoot } from "react-dom/client";
import "@fontsource-variable/atkinson-hyperlegible-next";
import "@fontsource-variable/atkinson-hyperlegible-mono";
import "./index.css";
import App from "./app/App.jsx";

createRoot(document.getElementById("root")).render(<App />);
