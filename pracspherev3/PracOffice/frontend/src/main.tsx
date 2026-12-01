import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { App as AntApp, ConfigProvider } from "antd";
import enGB from "antd/locale/en_GB";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import App from "./App";
import { AuthProvider } from "./auth";
import "@fontsource-variable/inter";
import "./styles/tokens.css";
import "./styles/utilities.css";
import "./styles/components.css";
import "./styles/shell.css";
import "./styles.css";
import { darkTheme, theme } from "./app/theme";
import { applyTheme, ThemeModeProvider } from "./components/shell";

applyTheme(); // before the first paint, so a dark choice does not flash light

const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } });

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <ThemeModeProvider light={theme} dark={darkTheme}>
      {(antdTheme) => (
        <ConfigProvider locale={enGB} theme={antdTheme}>
          <AntApp>
            <QueryClientProvider client={qc}>
              <BrowserRouter>
                <AuthProvider>
                  <App />
                </AuthProvider>
              </BrowserRouter>
            </QueryClientProvider>
          </AntApp>
        </ConfigProvider>
      )}
    </ThemeModeProvider>
  </StrictMode>,
);
