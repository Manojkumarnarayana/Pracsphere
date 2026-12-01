import { PRACBROW_BATCH_PROGRESS } from "../constants/messages";

// Fire-and-forget: called from content-script automation code to surface a
// system notification (background.ts's PRACBROW_BATCH_PROGRESS handler) for
// each step, since the popup that started the batch is long gone by the
// time it's running (see runBatchOnPortal.ts).
export function reportBatchProgress(message: string): void {
  void browser.runtime.sendMessage({ type: PRACBROW_BATCH_PROGRESS, message }).catch(() => undefined);
}
