import { workflow } from "../../automation/workflows/workflow";

export async function mcaRegisteredOfficeChangeWorkflowExample(input: {
  clientId: string;
  userID: string;
  password: string;
  cin: string;
  addressProofFile?: string;
  boardResolutionFile?: string;
}) {
  return await workflow("mca.registeredOfficeChange")
    .forClient(input.clientId)
    .usingData(input)
    .validateRequiredData()
    .openPortal("mca")
    .login({ userID: input.userID, password: input.password })
    .openForm("INC-22")
    .prefillCompany()
    .uploadAttachments()
    .checkForm()
    .pauseForReview("Verify INC-22 before DSC")
    .manualDsc()
    .manualPayment()
    .captureAcknowledgement()
    .run();
}

