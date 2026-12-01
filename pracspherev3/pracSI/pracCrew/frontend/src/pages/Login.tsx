import { Alert, Button, Card, Spin, Typography } from "antd";
import { useEffect } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { useAuth } from "../auth";
import { APP_NAME } from "../config";
import { hasSsoError, safeNext, signInUrl, signOutUrl, takeRedirectAttempt } from "../sso";

/** Hosted sign-in only: redirect to PracSphere sign-in, which returns here with #ticket=. */
export default function Login() {
  const { user, loading, notice, signInOrigin, configReady } = useAuth();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const failed = !!notice || hasSsoError(window.location.search);
  const go = () => window.location.assign(signInUrl(window.location.origin, next, signInOrigin));

  useEffect(() => {
    if (!user && !loading && configReady && !failed && takeRedirectAttempt(window.sessionStorage, window.location.search)) go();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, loading, failed, configReady]);

  if (user) return <Navigate to={next} replace />;
  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", background: "var(--bg, #f5f6f8)", padding: 16 }}>
      <Card style={{ width: 420, maxWidth: "100%" }}>
        <Typography.Title level={3} style={{ marginTop: 0 }}>{APP_NAME}</Typography.Title>
        {loading || !failed ? (
          <div style={{ display: "flex", gap: 12, alignItems: "center" }}><Spin /> Signing you in with PracSphere…</div>
        ) : (
          <>
            <Alert type="error" showIcon title={notice || "Sign-in could not be completed."} style={{ marginBottom: 16 }} />
            <Button type="primary" onClick={go} block>Try again</Button>
            <Button type="link" block onClick={() => window.location.assign(signOutUrl(window.location.origin + "/login", signInOrigin))}>
              Sign in as someone else
            </Button>
          </>
        )}
      </Card>
    </div>
  );
}
