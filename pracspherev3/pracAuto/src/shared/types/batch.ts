import type { PortalName } from "../../automation/dsl/types";

export type AutomationBatchStatus =
  | "pending"
  | "claimed"
  | "running"
  | "paused"
  | "manual_action_required"
  | "completed"
  | "failed"
  | "cancelled"
  | "not_implemented";

export type AutomationBatchStep = {
  id: string;
  type: string;
  portal?: PortalName;
  action?: string;
  label?: string;
  selector?: string;
  value?: any;
  payload?: Record<string, any>;
  requiresManual?: boolean;
};

export type AutomationBatch = {
  id: string;
  runId?: string;
  clientId?: string;
  clientName?: string;
  portal: PortalName;
  action: string;
  workflow?: string;
  credentialRef?: {
    id?: string;
    label?: string;
    type?: string;
  };
  payload?: Record<string, any>;
  steps?: AutomationBatchStep[];
  status: AutomationBatchStatus;
  assignedTo?: string;
  createdAt?: string;
  scheduledAt?: string;
  notes?: string;
};

export type AutomationBatchResult = {
  success: boolean;
  batchId: string;
  runId?: string;
  status: AutomationBatchStatus;
  message?: string;
  data?: any;
  error?: string;
  logs?: string[];
  completedSteps?: string[];
  failedStepId?: string;
  manualAction?: {
    type: "captcha" | "otp" | "dsc" | "payment" | "review" | "other";
    message: string;
  };
};

