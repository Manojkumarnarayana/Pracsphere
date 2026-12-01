import { PRACBROW_RUN_BATCH } from "../constants/messages";
import type { AutomationBatch, AutomationBatchResult } from "../types/batch";

// Must be called from the background script, not the popup: opening a new
// active tab steals focus from the popup, and MV3 closes the popup (killing
// its JS) the instant that happens — so anything awaiting the tab load or
// content-script response has to live somewhere that survives that.
export async function runBatchOnPortalTab(batch: AutomationBatch): Promise<AutomationBatchResult> {
  const portalUrl = typeof batch.payload?.portalUrl === "string" ? batch.payload.portalUrl : undefined;
  if (!portalUrl) {
    throw new Error("This batch has no portal URL to open");
  }

  const tab = await browser.tabs.create({ url: portalUrl, active: true });
  if (tab.id === undefined) {
    throw new Error("Could not open a tab for the portal");
  }

  await waitForTabLoad(tab.id);
  return await sendRunBatch(tab.id, batch);
}

function waitForTabLoad(tabId: number): Promise<void> {
  return new Promise(resolve => {
    const finish = () => {
      browser.tabs.onUpdated.removeListener(listener);
      resolve();
    };
    const listener = (updatedTabId: number, info: { status?: string }) => {
      if (updatedTabId === tabId && info.status === "complete") finish();
    };
    browser.tabs.onUpdated.addListener(listener);
    void browser.tabs.get(tabId).then(tab => {
      if (tab.status === "complete") finish();
    });
  });
}

// document_idle can still beat the content script's listener registration on
// heavier SPA portals, so retry briefly instead of failing on the first miss.
async function sendRunBatch(
  tabId: number,
  batch: AutomationBatch,
  attempts = 6,
  delayMs = 500
): Promise<AutomationBatchResult> {
  let lastError: unknown;
  for (let attempt = 0; attempt < attempts; attempt++) {
    try {
      return await browser.tabs.sendMessage(tabId, {
        type: PRACBROW_RUN_BATCH,
        payload: batch
      });
    } catch (err) {
      lastError = err;
      await new Promise(resolve => setTimeout(resolve, delayMs));
    }
  }
  throw lastError instanceof Error ? lastError : new Error(String(lastError));
}
