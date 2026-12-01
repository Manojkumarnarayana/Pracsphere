import { PRACBROW_RUN_AUTOMATION } from "../constants/messages";
import type { AutomationRequest, AutomationResponse } from "../types/automation";

export async function sendAutomationToActiveTab(request: AutomationRequest): Promise<AutomationResponse> {
  const [tab] = await browser.tabs.query({ active: true, currentWindow: true });

  if (!tab?.id) {
    throw new Error("No active tab found");
  }

  return await browser.tabs.sendMessage(tab.id, {
    type: PRACBROW_RUN_AUTOMATION,
    payload: request
  });
}

