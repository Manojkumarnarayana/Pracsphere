import type { AutomationResult } from "../../automation/core/types";
import type { AutomationActionType } from "../../automation/registry/actionTypes";

export type { AutomationResult };

export type AutomationCredentials = {
  username: string;
  password: string;
  tan?: string;
};

export type AutomationRequest = {
  action: AutomationActionType | string;
  credentials?: AutomationCredentials;
  formData?: Record<string, unknown>;
};

export type AutomationResponse = AutomationResult;

