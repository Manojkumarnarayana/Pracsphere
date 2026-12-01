import { workflow } from "../../automation/workflows/workflow";

export async function mcaNameChangeWorkflowExample(input: {
  clientId: string;
  userID: string;
  password: string;
  cin: string;
  newName: string;
  boardResolutionFile?: string;
}) {
  return await workflow("mca.nameChange")
    .forClient(input.clientId)
    .usingData(input)
    .validateRequiredData()
    .openPortal("mca")
    .login({ userID: input.userID, password: input.password })
    .openForm("INC-24")
    .prefillCompany()
    .uploadAttachments()
    .checkForm()
    .pauseForReview("Verify INC-24 before DSC")
    .manualDsc()
    .manualPayment()
    .captureAcknowledgement()
    .run();
}

