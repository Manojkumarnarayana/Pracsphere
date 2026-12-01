
import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { appFetch, jsonBody } from "../lib/api";
import { usePortal } from "../components/portal-context";
import { Card, CodeBlock, Notice } from "../components/ui";

export default function AuthenticatorPage() {
  const portal = usePortal();
  const [identityId, setIdentityId] = useState("");
  const [deviceName, setDeviceName] = useState("Prac2FA Authenticator");
  const [apiBase, setApiBase] = useState("http://192.168.1.10:8082");
  const [result, setResult] = useState<any>(null);
  const [qr, setQr] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!result?.pairing_uri) {
      setQr("");
      return;
    }

    QRCode.toDataURL(result.pairing_uri, {
      width: 320,
      margin: 2,
      errorCorrectionLevel: "M",
    })
      .then(setQr)
      .catch((e) =>
        setError(e instanceof Error ? e.message : String(e)),
      );
  }, [result]);

  async function createEnrollment() {
    setError("");
    setQr("");

    try {
      const data = await appFetch<any>(
        `identities/${identityId}/mobile-enrollments`,
        portal.applicationKey,
        {
          method: "POST",
          ...jsonBody({
            api_base: apiBase,
            device_name: deviceName,
          }),
        },
      );

      setResult(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  return (
    <div className="stack">
      <div className="pageTitle">
        <div>
          <span className="eyebrow">Authenticator</span>
          <h1>Pair mobile authenticator</h1>
          <p>
            Create a 10-minute one-time pairing session without putting an
            application API key on the phone.
          </p>
        </div>
      </div>

      {!portal.applicationKey && (
        <Notice tone="warn">
          Load an application API key with device:write scope first.
        </Notice>
      )}

      {error && <Notice tone="danger">{error}</Notice>}

      <div className="grid grid2">
        <Card
          title="New mobile enrollment"
          subtitle="Use a LAN-reachable API address for a physical phone during local development."
        >
          <div className="formGrid">
            <div className="field">
              <label>Identity ID</label>
              <input
                className="input mono"
                value={identityId}
                onChange={(e) => setIdentityId(e.target.value)}
                placeholder="Identity UUID"
              />
            </div>

            <div className="field">
              <label>Device name</label>
              <input
                className="input"
                value={deviceName}
                onChange={(e) => setDeviceName(e.target.value)}
              />
            </div>

            <div className="field">
              <label>API base visible to the phone</label>
              <input
                className="input mono"
                value={apiBase}
                onChange={(e) => setApiBase(e.target.value)}
                placeholder="http://192.168.1.10:8082"
              />
            </div>

            <Notice tone="warn">
              Do not use localhost for a physical phone. Use this PC&apos;s LAN
              IP in development. Production pairing must use HTTPS.
            </Notice>

            <button
              className="btn primary"
              disabled={!portal.applicationKey || !identityId || !apiBase}
              onClick={() => void createEnrollment()}
            >
              Generate pairing QR
            </button>
          </div>
        </Card>

        <Card
          title="Pairing QR"
          subtitle="The enrollment secret is short-lived and is not stored in the mobile credential table."
        >
          <div className="cardBody">
            {qr ? (
              <div style={{ textAlign: "center" }}>
                <img
                  src={qr}
                  alt="Prac2FA authenticator pairing QR"
                  width={320}
                  height={320}
                  style={{ maxWidth: "100%", height: "auto" }}
                />
                <p className="muted">
                  Scan this with the Prac2FA Authenticator app.
                </p>
              </div>
            ) : (
              <div className="empty">Generate an enrollment to show a QR.</div>
            )}
          </div>
        </Card>
      </div>

      {result && (
        <Card
          title="Enrollment details"
          subtitle="The plaintext enrollment secret and pairing URI expire after 10 minutes."
        >
          <div className="cardBody">
            <CodeBlock value={result} />
            <div className="inline" style={{ marginTop: 10 }}>
              <button
                className="btn"
                onClick={() =>
                  navigator.clipboard.writeText(result.pairing_uri)
                }
              >
                Copy pairing link
              </button>
              <button
                className="btn"
                onClick={() => {
                  setResult(null);
                  setQr("");
                }}
              >
                Clear
              </button>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
