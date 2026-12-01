import { workflow } from "../../automation/workflows/workflow";

export async function tracesDownloadForm16WorkflowExample(input: {
  clientId: string;
  userID: string;
  password: string;
  tan: string;
  financialYear: string;
}) {
  return await workflow("traces.downloadForm16")
    .forClient(input.clientId)
    .usingData(input)
    .validateRequiredData()
    .openPortal("traces")
    .login({ userID: input.userID, password: input.password, tan: input.tan })
    .run();
}
