import { useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { useAuth } from "../auth";
import { APP_NAME } from "../config";
import { AccountProfile, AccountSettings, type AccountApi } from "../components/shell";

/** The Account menu's pages (pracappsdesign DESIGN.md section 4.3); the screens themselves are the design system's. */
const accountApi: AccountApi = (path, init) => api(path, init);

export function ProfilePage() {
  const navigate = useNavigate();
  return <AccountProfile api={accountApi} appName={APP_NAME} onOpenSettings={() => navigate("/account/settings")} />;
}

export function AccountSettingsPage() {
  const navigate = useNavigate();
  const { logout } = useAuth();
  return <AccountSettings api={accountApi} onOpenProfile={() => navigate("/account")} onSignOut={() => void logout()} />;
}
