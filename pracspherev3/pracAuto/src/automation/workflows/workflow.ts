import { WorkflowAutomation } from "./WorkflowAutomation";
import type { WorkflowName } from "./types";

export function workflow(name: WorkflowName): WorkflowAutomation {
  return new WorkflowAutomation(name);
}

export { WorkflowAutomation };
export type { WorkflowName };

