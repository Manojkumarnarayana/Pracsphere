import type { Metadata } from "next";
import Link from "next/link";
import { ArchitectureDiagram } from "@/components/architecture-diagram";
import { Eyebrow, Pill } from "@/components/badge";
import { Icon } from "@/components/icons";
import { Container, Section } from "@/components/section";
import { apps } from "@/data/apps";

export const metadata: Metadata = {
  title: "Platform",
  description:
    "How the PracSphere products fit together: one sign-in through PracAuth, one party master in PracHub, the finance boundary with PracSync, the enterprise service platform, and the local-only tools.",
};

const principles = [
  {
    title: "One sign-in, one party master, separate apps",
    body: "Every app has its own Python backend and its own database and talks to the others only over HTTP. People sign in once through PracAuth, with Prac2FA as the second factor, and PracHub keeps the one party record every app links to.",
    icon: "layers" as const,
  },
  {
    title: "Accounting has one source of truth",
    body: "PracSync owns everything that touches TallyPrime. PracSupport's roadmap says it outright: no accounting functionality is introduced there. Boundaries are written down, not implied.",
    icon: "scale" as const,
  },
  {
    title: "Humans stay on the legally meaningful step",
    body: "Portal automation — whether the browser extension or the desktop runner — pauses on CAPTCHA, OTP, DSC signing, payment and final submission. It prepares; a person submits.",
    icon: "shield" as const,
  },
  {
    title: "Sensitive data stays local by default",
    body: "The tools workbench, PDF apps and colour picker do all processing on-device.",
    icon: "bolt" as const,
  },
];

const flows = [
  {
    title: "Client work, end to end",
    steps: [
      "A lead arrives through Praclead",
      "The client is recorded once in PracHub's party master",
      "The client answers document requests through PracClientPortal",
      "Filings are worked as checklists in PracROC, PracGST and PracTax; portal automation prefills the government forms",
      "Invoices and receipts close the loop in PracFinance",
    ],
  },
  {
    title: "Books to boardroom",
    steps: [
      "PracSync's autosync loop pulls TallyPrime into PostgreSQL every five minutes",
      "Every page reads from the local database — Tally is never queried live",
      "Proposed writes land in an outbox and wait for a human approval",
      "Approved entries push back to Tally and re-sync",
      "Close, reconciliation and GST returns build on the synced ledger",
    ],
  },
  {
    title: "Ticket to deployment",
    steps: [
      "An incident is raised in PracSupport by an agent or an endpoint monitor",
      "It links to a problem, then to a delivery bug in the backlog",
      "Commit → pull request → pipeline → release form one change chain",
      "An approval gate precedes deployment; a health check follows it",
      "The unified event model feeds audit, dashboards and AI correlation",
    ],
  },
];

export default function PlatformPage() {
  const shapes = [
    { label: "Self-contained binary", match: /binary|sidecar/i },
    { label: "Docker / Compose", match: /docker|compose/i },
    { label: "Progressive web app", match: /pwa/i },
    { label: "Desktop (Tauri / PySide)", match: /tauri|desktop|pyside/i },
    { label: "Browser extension", match: /extension/i },
    { label: "Mobile (Expo / Android)", match: /expo|android|apk/i },
  ];

  return (
    <>
      <section className="border-b border-line bg-bg-elev">
        <Container className="py-16 sm:py-20">
          <Eyebrow>Platform</Eyebrow>
          <h1 className="mt-2 text-4xl font-semibold tracking-tight sm:text-5xl">
            How the pieces fit together
          </h1>
          <p className="mt-4 max-w-2xl text-lg text-fg-muted">
            PracSphere is not one monolith and not a pile of unrelated apps. It
            is a shared practice-management core with clearly bounded
            neighbours — finance, enterprise service delivery and local tools —
            and a set of thin clients around each.
          </p>
        </Container>
      </section>

      <Section eyebrow="Topology" title="System map">
        <ArchitectureDiagram />
      </Section>

      <Section
        eyebrow="Design principles"
        title="Four rules the suite is built around"
        className="border-y border-line bg-bg-elev"
      >
        <div className="grid gap-5 md:grid-cols-2">
          {principles.map((p) => (
            <article key={p.title} className="card p-6">
              <span className="inline-flex size-10 items-center justify-center rounded-xl bg-accent-soft text-accent">
                <Icon name={p.icon} />
              </span>
              <h3 className="mt-4 text-lg font-semibold">{p.title}</h3>
              <p className="mt-2 text-sm text-fg-muted">{p.body}</p>
            </article>
          ))}
        </div>
      </Section>

      <Section eyebrow="Journeys" title="Three flows that cross product lines">
        <div className="grid gap-6 lg:grid-cols-3">
          {flows.map((f) => (
            <div key={f.title} className="rounded-2xl border border-line bg-bg-elev p-6">
              <h3 className="font-semibold">{f.title}</h3>
              <ol className="mt-4 space-y-3">
                {f.steps.map((s, i) => (
                  <li key={s} className="flex gap-3 text-sm text-fg-muted">
                    <span className="mt-0.5 inline-flex size-5 shrink-0 items-center justify-center rounded-full bg-accent-soft font-mono text-[10px] font-semibold text-accent">
                      {i + 1}
                    </span>
                    {s}
                  </li>
                ))}
              </ol>
            </div>
          ))}
        </div>
      </Section>

      <Section
        eyebrow="Deployment"
        title="Ships in whatever shape the firm needs"
        lede="Most products offer more than one delivery mode. The matrix below is derived from each app's deployment metadata."
        className="border-t border-line bg-bg-elev"
      >
        <div className="overflow-x-auto rounded-2xl border border-line">
          <table className="w-full min-w-[720px] text-sm">
            <thead className="bg-bg-muted text-left text-xs uppercase tracking-wider text-fg-faint">
              <tr>
                <th className="px-4 py-3 font-medium">App</th>
                {shapes.map((s) => (
                  <th key={s.label} className="px-3 py-3 text-center font-medium">{s.label}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-line bg-bg-elev">
              {apps.filter((a) => a.status !== "stub").map((a) => {
                const hay = `${a.deployment.shape} ${a.deployment.notes ?? ""}`;
                return (
                  <tr key={a.slug}>
                    <td className="px-4 py-3">
                      <Link href={`/apps/${a.slug}`} className="font-medium hover:text-accent">{a.name}</Link>
                    </td>
                    {shapes.map((s) => (
                      <td key={s.label} className="px-3 py-3 text-center">
                        {s.match.test(hay) ? (
                          <span className="inline-flex size-5 items-center justify-center rounded-full bg-accent-soft text-accent">
                            <Icon name="check" className="size-3" strokeWidth={3} />
                          </span>
                        ) : (
                          <span className="text-fg-faint">—</span>
                        )}
                      </td>
                    ))}
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <p className="mt-4 text-xs text-fg-faint">
          <Pill>Note</Pill>{" "}
          <span className="ml-1">Planned apps with no code yet are omitted from the matrix.</span>
        </p>
      </Section>
    </>
  );
}
