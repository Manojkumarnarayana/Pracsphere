import { notImplemented } from "../../automation/core/notImplemented";
import type { AutomationResult } from "../../automation/core/types";

// gap1 P0-05: every MCA form, download, search and status helper is a placeholder. It used to return success: true
// without touching the page; it now returns status "not_implemented". The form data is not echoed back.
export function mcaPlaceholder(action: string, _data?: Record<string, unknown>): AutomationResult {
  return notImplemented(action, `MCA ${action}`);
}
