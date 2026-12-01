
import { useEffect, useState } from "react";
import { adminFetch, appFetch, jsonBody } from "../lib/api";
import { usePortal } from "../components/portal-context";
import { Card, CodeBlock, Empty, Notice } from "../components/ui";

type Policy = {
  enabled: boolean;
  minimum_identity_assurance: string;
  default_required_strength: string;
  payment_required_strength: string;
  admin_required_strength: string;
  document_required_strength: string;
  allow_recovery: boolean;
  transaction_ttl_seconds: number;
  assertion_ttl_seconds: number;
  version: number;
};

type Transaction = {
  id: string;
  identity_id: string;
  type: string;
  status: string;
  required_strength: string;
  identity_assurance: string;
  digest_sha256: string;
  challenge_method?: string;
  assertion_key_id?: string;
  expires_at: string;
  created_at: string;
};

type Assurance = {
  identity_id: string;
  level: string;
  source?: string;
  verified_attributes: string[];
  evidence_reference_hash?: string;
  expires_at?: string;
};

type JWK = {
  kid: string;
  alg: string;
  kty: string;
  crv: string;
};

const defaultPolicy: Policy = {
  enabled: true,
  minimum_identity_assurance: "UNVERIFIED",
  default_required_strength: "MFA",
  payment_required_strength: "DEVICE_BOUND",
  admin_required_strength: "PHISHING_RESISTANT",
  document_required_strength: "PHISHING_RESISTANT",
  allow_recovery: false,
  transaction_ttl_seconds: 600,
  assertion_ttl_seconds: 300,
  version: 1,
};

const strengths = [
  "ANY",
  "MFA",
  "DEVICE_BOUND",
  "PHISHING_RESISTANT",
];

export default function TransactionsPage() {
  const portal = usePortal();
  const [policy, setPolicy] = useState<Policy>(defaultPolicy);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [keys, setKeys] = useState<JWK[]>([]);
  const [identityID, setIdentityID] = useState("");
  const [assurance, setAssurance] = useState<Assurance | null>(null);
  const [assuranceLevel, setAssuranceLevel] = useState("VERIFIED");
  const [assuranceSource, setAssuranceSource] = useState("ADMIN_VERIFIED");
  const [attributes, setAttributes] = useState("email,display_name");
  const [evidenceReference, setEvidenceReference] = useState("");
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [txnIdentity, setTxnIdentity] = useState("");
  const [txnType, setTxnType] = useState("PAYMENT");
  const [txnPayload, setTxnPayload] = useState(
    '{\n  "amount": "125.00",\n  "currency": "EUR",\n  "beneficiary": "ACME Corp"\n}',
  );
  const [txnId, setTxnId] = useState("");
  const [txnChallengeId, setTxnChallengeId] = useState("");
  const [assertion, setAssertion] = useState("");
  const [txnOutput, setTxnOutput] = useState<any>(null);

  async function load() {
    setError("");
    if (!portal.applicationId) {
      setTransactions([]);
      setKeys([]);
      setPolicy(defaultPolicy);
      return;
    }

    try {
      const [policyData, transactionData, keyData] = await Promise.all([
        adminFetch<Policy>(
          `applications/${portal.applicationId}/transaction-signing/policy`,
        ),
        adminFetch<{ items: Transaction[] }>(
          `applications/${portal.applicationId}/transactions?limit=50`,
        ),
        adminFetch<{ keys: JWK[] }>(
          `applications/${portal.applicationId}/transaction-signing/keys`,
        ),
      ]);

      setPolicy(policyData);
      setTransactions(transactionData.items || []);
      setKeys(keyData.keys || []);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  useEffect(() => {
    if (portal.ready) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [portal.ready, portal.applicationId]);

  async function savePolicy() {
    if (!portal.applicationId) return;
    setError("");
    setMessage("");

    try {
      const result = await adminFetch<Policy>(
        `applications/${portal.applicationId}/transaction-signing/policy`,
        {
          method: "PUT",
          ...jsonBody({
            enabled: policy.enabled,
            minimum_identity_assurance:
              policy.minimum_identity_assurance,
            default_required_strength:
              policy.default_required_strength,
            payment_required_strength:
              policy.payment_required_strength,
            admin_required_strength:
              policy.admin_required_strength,
            document_required_strength:
              policy.document_required_strength,
            allow_recovery: policy.allow_recovery,
            transaction_ttl_seconds:
              Number(policy.transaction_ttl_seconds),
            assertion_ttl_seconds:
              Number(policy.assertion_ttl_seconds),
          }),
        },
      );
      setPolicy(result);
      setMessage(`Transaction policy saved as version ${result.version}.`);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function loadAssurance() {
    if (!portal.applicationId || !identityID) return;
    setError("");
    try {
      const result = await adminFetch<Assurance>(
        `applications/${portal.applicationId}/identities/${identityID}/assurance`,
      );
      setAssurance(result);
      setAssuranceLevel(result.level);
      setAssuranceSource(result.source || "ADMIN_VERIFIED");
      setAttributes((result.verified_attributes || []).join(","));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function saveAssurance() {
    if (!portal.applicationId || !identityID) return;
    setError("");
    setMessage("");

    try {
      const result = await adminFetch<Assurance>(
        `applications/${portal.applicationId}/identities/${identityID}/assurance`,
        {
          method: "PUT",
          ...jsonBody({
            level: assuranceLevel,
            source: assuranceSource,
            verified_attributes: attributes
              .split(",")
              .map((value) => value.trim())
              .filter(Boolean),
            evidence_reference: evidenceReference,
          }),
        },
      );
      setAssurance(result);
      setEvidenceReference("");
      setMessage(
        "Identity assurance updated. The raw evidence reference was not stored.",
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function rotateKey() {
    if (!portal.applicationId) return;
    setError("");
    setMessage("");
    try {
      await adminFetch(
        `applications/${portal.applicationId}/transaction-signing/keys/rotate`,
        { method: "POST" },
      );
      setMessage("Transaction assertion signing key rotated.");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function createTxn() {
    setError("");
    setTxnOutput(null);
    try {
      let payload: Record<string, unknown>;
      try {
        payload = JSON.parse(txnPayload);
      } catch {
        throw new Error("Transaction payload must be valid JSON.");
      }
      const result = await appFetch<any>("transactions", portal.applicationKey, {
        method: "POST",
        ...jsonBody({
          identity_id: txnIdentity,
          type: txnType,
          expires_in_seconds: 600,
          payload,
          display: { summary: "Portal transaction tester" },
        }),
      });
      setTxnOutput(result);
      setTxnId(result.transaction?.id || "");
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function bindTxnChallenge() {
    setError("");
    try {
      setTxnOutput(
        await appFetch<any>(
          `transactions/${txnId}/bind-challenge`,
          portal.applicationKey,
          { method: "POST", ...jsonBody({ challenge_id: txnChallengeId }) },
        ),
      );
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function finalizeTxn() {
    setError("");
    try {
      const result = await appFetch<any>(
        `transactions/${txnId}/finalize`,
        portal.applicationKey,
        { method: "POST" },
      );
      setTxnOutput(result);
      if (result.assertion) setAssertion(result.assertion);
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function cancelTxn() {
    setError("");
    try {
      setTxnOutput(
        await appFetch<any>(
          `transactions/${txnId}/cancel`,
          portal.applicationKey,
          { method: "POST" },
        ),
      );
      await load();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  async function verifyAssertion() {
    setError("");
    try {
      setTxnOutput(
        await appFetch<any>("transaction-signing/verify", portal.applicationKey, {
          method: "POST",
          ...jsonBody({ assertion }),
        }),
      );
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }

  function strengthSelect(
    label: string,
    value: string,
    field:
      | "default_required_strength"
      | "payment_required_strength"
      | "admin_required_strength"
      | "document_required_strength",
  ) {
    return (
      <div className="field">
        <label>{label}</label>
        <select
          className="input"
          value={value}
          onChange={(e) =>
            setPolicy({ ...policy, [field]: e.target.value })
          }
        >
          {strengths.map((item) => (
            <option key={item}>{item}</option>
          ))}
        </select>
      </div>
    );
  }

  return (
    <div className="stack">
      <div className="pageTitle">
        <div>
          <span className="eyebrow">Dynamic transaction binding</span>
          <h1>Transaction Assurance</h1>
          <p>
            Bind strong authentication to an immutable transaction digest and
            issue Ed25519-signed approval assertions.
          </p>
        </div>
        <button className="btn" onClick={() => void load()}>
          Refresh
        </button>
      </div>

      {!portal.applicationId && (
        <Notice tone="warn">Select an active application first.</Notice>
      )}
      {error && <Notice tone="danger">{error}</Notice>}
      {message && <Notice tone="info">{message}</Notice>}

      <div className="grid grid2">
        <Card
          title="Transaction policy"
          subtitle="These minimums cannot be weakened by a transaction request."
        >
          <div className="formGrid">
            <label className="inline">
              <input
                type="checkbox"
                checked={policy.enabled}
                onChange={(e) =>
                  setPolicy({ ...policy, enabled: e.target.checked })
                }
              />
              <strong>Transaction signing enabled</strong>
            </label>

            <div className="field">
              <label>Minimum identity assurance</label>
              <select
                className="input"
                value={policy.minimum_identity_assurance}
                onChange={(e) =>
                  setPolicy({
                    ...policy,
                    minimum_identity_assurance: e.target.value,
                  })
                }
              >
                <option>UNVERIFIED</option>
                <option>DECLARED</option>
                <option>VERIFIED</option>
                <option>HIGH_ASSURANCE</option>
              </select>
            </div>

            <div className="formRow">
              {strengthSelect(
                "CUSTOM default",
                policy.default_required_strength,
                "default_required_strength",
              )}
              {strengthSelect(
                "PAYMENT",
                policy.payment_required_strength,
                "payment_required_strength",
              )}
            </div>

            <div className="formRow">
              {strengthSelect(
                "ADMIN_ACTION",
                policy.admin_required_strength,
                "admin_required_strength",
              )}
              {strengthSelect(
                "DOCUMENT_SIGN",
                policy.document_required_strength,
                "document_required_strength",
              )}
            </div>

            <div className="formRow">
              <div className="field">
                <label>Transaction TTL (seconds)</label>
                <input
                  className="input"
                  type="number"
                  min={60}
                  max={3600}
                  value={policy.transaction_ttl_seconds}
                  onChange={(e) =>
                    setPolicy({
                      ...policy,
                      transaction_ttl_seconds: Number(e.target.value),
                    })
                  }
                />
              </div>
              <div className="field">
                <label>Assertion TTL (seconds)</label>
                <input
                  className="input"
                  type="number"
                  min={60}
                  max={900}
                  value={policy.assertion_ttl_seconds}
                  onChange={(e) =>
                    setPolicy({
                      ...policy,
                      assertion_ttl_seconds: Number(e.target.value),
                    })
                  }
                />
              </div>
            </div>

            <label className="inline">
              <input
                type="checkbox"
                checked={policy.allow_recovery}
                onChange={(e) =>
                  setPolicy({
                    ...policy,
                    allow_recovery: e.target.checked,
                  })
                }
              />
              <strong>Allow RECOVERY for transaction approval</strong>
            </label>

            <button className="btn primary" onClick={() => void savePolicy()}>
              Save transaction policy
            </button>
          </div>
        </Card>

        <Card
          title="Identity assurance"
          subtitle="Prac2FA records an assurance assertion; it does not pretend to perform KYC by itself."
        >
          <div className="formGrid">
            <div className="field">
              <label>Identity UUID</label>
              <input
                className="input mono"
                value={identityID}
                onChange={(e) => setIdentityID(e.target.value)}
                placeholder="Identity UUID"
              />
            </div>

            <div className="formRow">
              <button
                className="btn"
                disabled={!identityID}
                onClick={() => void loadAssurance()}
              >
                Load assurance
              </button>
            </div>

            <div className="formRow">
              <div className="field">
                <label>Assurance level</label>
                <select
                  className="input"
                  value={assuranceLevel}
                  onChange={(e) => setAssuranceLevel(e.target.value)}
                >
                  <option>UNVERIFIED</option>
                  <option>DECLARED</option>
                  <option>VERIFIED</option>
                  <option>HIGH_ASSURANCE</option>
                </select>
              </div>
              <div className="field">
                <label>Source</label>
                <input
                  className="input"
                  value={assuranceSource}
                  onChange={(e) => setAssuranceSource(e.target.value)}
                />
              </div>
            </div>

            <div className="field">
              <label>Verified attributes</label>
              <input
                className="input"
                value={attributes}
                onChange={(e) => setAttributes(e.target.value)}
                placeholder="email,display_name"
              />
            </div>

            <div className="field">
              <label>Evidence reference</label>
              <input
                className="input mono"
                value={evidenceReference}
                onChange={(e) => setEvidenceReference(e.target.value)}
                placeholder="Internal case/reference — hashed before storage"
              />
            </div>

            <button
              className="btn primary"
              disabled={!identityID}
              onClick={() => void saveAssurance()}
            >
              Save assurance
            </button>

            {assurance && <CodeBlock value={assurance} />}
          </div>
        </Card>
      </div>

      <Card
        title="Transaction assertion keys"
        subtitle="Ed25519 public keys remain in the JWKS grace window after rotation."
        actions={
          <button className="btn" onClick={() => void rotateKey()}>
            Rotate signing key
          </button>
        }
      >
        {keys.length === 0 ? (
          <Empty>
            No signing key exists yet. One is created automatically on the
            first successful transaction finalization.
          </Empty>
        ) : (
          <CodeBlock value={{ keys }} />
        )}
      </Card>

      <div className="grid grid2">
        <Card
          title="Transaction tester — application plane"
          subtitle="Create a step-up transaction, bind an approved challenge, then finalize to receive the Ed25519 assertion. Requires an application API key with transaction scopes."
        >
          <div className="formGrid">
            {!portal.applicationKey && (
              <Notice tone="warn">
                Load an application API key on the Applications page first.
              </Notice>
            )}
            <div className="formRow">
              <div className="field">
                <label>Identity ID</label>
                <input
                  className="input mono"
                  value={txnIdentity}
                  onChange={(e) => setTxnIdentity(e.target.value)}
                />
              </div>
              <div className="field">
                <label>Type</label>
                <select
                  className="select"
                  value={txnType}
                  onChange={(e) => setTxnType(e.target.value)}
                >
                  <option>PAYMENT</option>
                  <option>ADMIN_ACTION</option>
                  <option>DOCUMENT_SIGN</option>
                  <option>CUSTOM</option>
                </select>
              </div>
            </div>
            <div className="field">
              <label>Payload (immutably hashed into the digest)</label>
              <textarea
                className="textarea mono"
                rows={5}
                value={txnPayload}
                onChange={(e) => setTxnPayload(e.target.value)}
              />
            </div>
            <button
              className="btn primary"
              disabled={!portal.applicationKey || !txnIdentity}
              onClick={() => void createTxn()}
            >
              Create transaction
            </button>
            <div className="formRow">
              <div className="field">
                <label>Transaction ID</label>
                <input
                  className="input mono"
                  value={txnId}
                  onChange={(e) => setTxnId(e.target.value)}
                />
              </div>
              <div className="field">
                <label>Challenge ID (approved, from Challenges page)</label>
                <input
                  className="input mono"
                  value={txnChallengeId}
                  onChange={(e) => setTxnChallengeId(e.target.value)}
                />
              </div>
            </div>
            <div className="inline">
              <button
                className="btn"
                disabled={!portal.applicationKey || !txnId || !txnChallengeId}
                onClick={() => void bindTxnChallenge()}
              >
                Bind challenge
              </button>
              <button
                className="btn primary"
                disabled={!portal.applicationKey || !txnId}
                onClick={() => void finalizeTxn()}
              >
                Finalize & issue assertion
              </button>
              <button
                className="btn danger"
                disabled={!portal.applicationKey || !txnId}
                onClick={() => void cancelTxn()}
              >
                Cancel
              </button>
            </div>
            <div className="field">
              <label>Assertion (JWS) to verify</label>
              <textarea
                className="textarea mono"
                rows={3}
                value={assertion}
                onChange={(e) => setAssertion(e.target.value)}
              />
            </div>
            <button
              className="btn"
              disabled={!portal.applicationKey || !assertion}
              onClick={() => void verifyAssertion()}
            >
              Verify assertion
            </button>
          </div>
        </Card>
        <Card title="Tester output">
          <CodeBlock
            value={
              txnOutput || {
                message:
                  "Create a transaction to see the digest and challenge template.",
              }
            }
          />
        </Card>
      </div>

      <Card title="Recent step-up transactions">
        {transactions.length === 0 ? (
          <Empty>No step-up transactions found.</Empty>
        ) : (
          <div className="tableWrap">
            <table>
              <thead>
                <tr>
                  <th>Created</th>
                  <th>Type</th>
                  <th>Identity</th>
                  <th>Strength</th>
                  <th>Assurance</th>
                  <th>Status</th>
                  <th>Method</th>
                  <th>Digest</th>
                </tr>
              </thead>
              <tbody>
                {transactions.map((item) => (
                  <tr key={item.id}>
                    <td>{new Date(item.created_at).toLocaleString()}</td>
                    <td>{item.type}</td>
                    <td className="mono">{item.identity_id}</td>
                    <td>{item.required_strength}</td>
                    <td>{item.identity_assurance}</td>
                    <td>{item.status}</td>
                    <td>{item.challenge_method || "—"}</td>
                    <td className="mono">
                      {item.digest_sha256.slice(0, 18)}…
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
