import { ImageResponse } from "next/og";
import { siteConfig } from "@/lib/site";
import { tokens, toneColors } from "@/app/theme";

export const alt = `${siteConfig.name} — ${siteConfig.tagline}`;
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: 72,
          background: `linear-gradient(135deg, ${tokens.navy} 0%, ${tokens.navyRaised} 55%, ${toneColors.teal.fg} 100%)`,
          color: tokens.surfaceMuted,
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
          <div
            style={{
              width: 64,
              height: 64,
              borderRadius: 18,
              background: `linear-gradient(135deg, ${tokens.primary}, ${toneColors.teal.strong})`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            <div style={{ width: 28, height: 28, borderRadius: 999, border: "4px solid white" }} />
          </div>
          <span style={{ fontSize: 40, fontWeight: 600 }}>{siteConfig.name}</span>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <span style={{ fontSize: 76, fontWeight: 700, lineHeight: 1.05, letterSpacing: -2, maxWidth: 1000 }}>
            Run your entire firm from one connected workspace.
          </span>
          <span style={{ fontSize: 30, opacity: 0.8, maxWidth: 960 }}>
            CRM · Clients · Workflows · Client portal · Team · Documents · Finance · Reports
          </span>
        </div>
      </div>
    ),
    size,
  );
}
