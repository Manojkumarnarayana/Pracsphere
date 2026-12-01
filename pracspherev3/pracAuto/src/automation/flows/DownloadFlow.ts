import { notImplemented } from "../core/notImplemented";
import type { AutomationResult } from "../core/types";

// gap1 P0-05: placeholder, reported as not_implemented.
export async function runDownloadFlow(action: string): Promise<AutomationResult> {
  return notImplemented(action, `Download ${action}`);
}
