import type { WorkflowName } from "./types";

export const workflowRequiredFields: Record<WorkflowName, string[]> = {
  "mca.directorAppointment": ["cin", "din", "appointmentDate", "designation"],
  "mca.registeredOfficeChange": ["cin"],
  "mca.nameChange": ["cin", "newName"],
  "gst.downloadGstr2b": ["financialYear", "period"],
  "incometax.downloadAis": [],
  "traces.downloadForm16": ["financialYear"]
};

