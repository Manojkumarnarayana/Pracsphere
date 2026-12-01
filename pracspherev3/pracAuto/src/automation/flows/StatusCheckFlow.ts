import { notImplemented } from "../core/notImplemented";
import type { AutomationResult } from "../core/types";

// gap1 P0-05: placeholder, so it reports not_implemented instead of "Status check placeholder completed".
export async function runStatusCheckFlow(action: string, _data?: Record<string, unknown>): Promise<AutomationResult> {
  return notImplemented(action, `Status check ${action}`);
}
