import { runAutomation, type AutomationPayload } from "./automationRegistry";
import type { AutomationBatch, AutomationBatchResult } from "../../shared/types/batch";
import type { AutomationResult } from "../core/types";

const PORTALS = ["gst", "incometax", "traces", "mca"] as const;
type ManualActionType = NonNullable<AutomationBatchResult["manualAction"]>["type"];

export async function runAutomationBatch(batch: AutomationBatch): Promise<AutomationBatchResult> {
  const logs: string[] = [`[PracBrow2] Starting batch ${batch.id}`];

  try {
    if (!PORTALS.includes(batch.portal)) {
      return {
        success: false,
        batchId: batch.id,
        runId: batch.runId,
        status: "failed",
        error: `Unsupported portal: ${batch.portal}`,
        logs
      };
    }

    if (!batch.action) {
      return {
        success: false,
        batchId: batch.id,
        runId: batch.runId,
        status: "failed",
        error: "Missing batch action",
        logs
      };
    }

    if (batch.steps?.some((step) => step.requiresManual)) {
      logs.push("[PracBrow2] Batch contains manual step markers");
    }

    const payload = toAutomationPayload(batch);
    const result = await runAutomation(payload);
    return toBatchResult(batch, result, logs);
  } catch (error) {
    return {
      success: false,
      batchId: batch.id,
      runId: batch.runId,
      status: "failed",
      error: error instanceof Error ? error.message : String(error),
      logs
    };
  }
}

// Keys that carry the claimed login. They go to `credentials` only, never into formData (which placeholders and the
// DSL used to echo back as result data). gap1 P0-05.
const CREDENTIAL_KEYS = new Set(["credentials", "username", "userID", "userId", "password", "pan", "tan"]);

function withoutCredentials(payload: Record<string, any>): Record<string, any> {
  return Object.fromEntries(Object.entries(payload).filter(([key]) => !CREDENTIAL_KEYS.has(key)));
}

function toAutomationPayload(batch: AutomationBatch): AutomationPayload {
  const payload = batch.payload || {};
  const credentials = readCredentials(payload);

  return {
    action: batch.action,
    credentials,
    formData: {
      ...withoutCredentials(payload),
      batchId: batch.id,
      runId: batch.runId,
      clientId: batch.clientId,
      credentialRef: batch.credentialRef,
      workflow: batch.workflow,
      steps: batch.steps
    }
  };
}

function readCredentials(payload: Record<string, any>): AutomationPayload["credentials"] {
  const source = payload.credentials && typeof payload.credentials === "object" ? payload.credentials : payload;
  const username = source.username || source.userID || source.userId || source.pan || source.tan;
  const password = source.password;

  if (!username || !password) return undefined;

  return {
    username: String(username),
    password: String(password),
    tan: source.tan ? String(source.tan) : undefined
  };
}

// gap1 P0-05: no fake success.
// - a placeholder (status "not_implemented") stays not_implemented;
// - "completed" needs evidence in result.data.evidence (acknowledgement, SRN, downloaded file). A run that says it
//   succeeded without evidence becomes a manual review, so nothing is reported to PracVault as done.
export function toBatchResult(
  batch: AutomationBatch,
  result: AutomationResult,
  logs: string[]
): AutomationBatchResult {
  const data = result.data && typeof result.data === "object" ? withoutCredentials(result.data as Record<string, any>) : result.data;

  if (result.status === "not_implemented") {
    return {
      success: false,
      batchId: batch.id,
      runId: batch.runId,
      status: "not_implemented",
      message: result.message,
      error: result.error,
      logs: [...logs, `[PracBrow2] Batch ${batch.id}: ${batch.action} is not implemented`]
    };
  }

  let manualAction = detectManualAction(result);
  if (!manualAction && result.success && !hasEvidence(result)) {
    manualAction = {
      type: "review",
      message: "No evidence of completion was captured. Check the portal, then mark the job in PracVault."
    };
  }
  const status = manualAction ? "manual_action_required" : result.success ? "completed" : "failed";

  return {
    success: result.success,
    batchId: batch.id,
    runId: batch.runId,
    status,
    message: result.message,
    data,
    error: result.error,
    logs: [...logs, `[PracBrow2] Batch ${batch.id} finished with ${status}`],
    completedSteps: status === "completed" ? batch.steps?.map((step) => step.id) : undefined,
    manualAction
  };
}

function hasEvidence(result: AutomationResult): boolean {
  const evidence = (result.data as any)?.evidence;
  if (!evidence) return false;
  if (Array.isArray(evidence)) return evidence.length > 0;
  if (typeof evidence === "object") return Object.keys(evidence).length > 0;
  return String(evidence).trim().length > 0;
}

function detectManualAction(result: AutomationResult): AutomationBatchResult["manualAction"] {
  const manualPauses = (result.data as any)?.manualPauses as Array<{ type?: string; message?: string }> | undefined;
  const pause = manualPauses?.[0];

  if (pause) {
    return {
      type: normalizeManualType(pause.type),
      message: pause.message || result.message || "Manual action required"
    };
  }

  const text = `${result.message || ""} ${result.error || ""}`.toLowerCase();
  if (text.includes("captcha")) return { type: "captcha", message: result.message || "Complete CAPTCHA manually" };
  if (text.includes("otp")) return { type: "otp", message: result.message || "Enter OTP manually" };
  if (text.includes("dsc")) return { type: "dsc", message: result.message || "Complete DSC signing manually" };
  if (text.includes("payment")) return { type: "payment", message: result.message || "Complete payment manually" };
  if (text.includes("review")) return { type: "review", message: result.message || "Manual review required" };

  return undefined;
}

function normalizeManualType(type?: string): ManualActionType {
  const normalized = String(type || "other").toLowerCase();
  if (normalized.includes("captcha")) return "captcha";
  if (normalized.includes("otp")) return "otp";
  if (normalized.includes("dsc")) return "dsc";
  if (normalized.includes("payment")) return "payment";
  if (normalized.includes("review")) return "review";
  return "other";
}
