// pracAuto connects to the portal job queue in PracVault with an agent token (PracCA and its password login are retired).
// The token is created by a signed-in person in PracVault > Portal logins > Agent tokens and acts only as them, only on
// the /api/agent/* routes.
export type BackendLoginInput = {
  serverUrl: string;
  agentToken: string;
};

export type BackendSession = {
  serverUrl: string;
  accessToken: string; // the agent token (pva_...), sent as X-Prac-Agent-Token
  user?: {
    id?: string;
    name?: string;
    email?: string;
  };
  expiresAt?: string;
  orgId?: string; // unused since PracCA; kept so stored sessions from older builds still parse
  loggedInAt: string;
};

export type BackendAuthState = {
  loggedIn: boolean;
  session: BackendSession | null;
};
