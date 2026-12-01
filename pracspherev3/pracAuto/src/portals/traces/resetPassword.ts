import { notImplemented } from "../../automation/core/notImplemented";
import type { AutomationResult } from "../../automation/core/types";

// gap1 P0-05: not built; reported as not_implemented, never as success.
export async function resetTracesPassword(): Promise<AutomationResult> {
  return notImplemented("reset-password-traces", "TRACES password reset");
}
