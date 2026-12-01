import type { FormAutomation } from "../dsl/FormAutomation";
import type { PortalAutomation } from "../dsl/PortalAutomation";
import type { AttachmentInput, FormDataInput, GovernmentFormName } from "./types";

export class GovernmentFormAutomation {
  private readonly form: FormAutomation;

  constructor(
    private readonly portal: PortalAutomation,
    private readonly formName: GovernmentFormName | string
  ) {
    this.form = this.portal.form(formName);
  }

  fill(data: FormDataInput): this {
    this.form.fill(data);
    return this;
  }

  attachments(files: AttachmentInput): this {
    this.form.attachments(files);
    return this;
  }

  check(buttonText = "Check Form"): this {
    this.form.check(buttonText);
    return this;
  }

  readErrors(): this {
    this.form.readErrors();
    return this;
  }

  pauseForReview(message = `Review ${this.formName} before continuing.`): this {
    this.form.pauseForReview(message);
    return this;
  }

  manualDsc(message = "Complete DSC signing manually."): this {
    this.portal.manualDsc(message);
    return this;
  }

  manualPayment(message = "Complete payment manually."): this {
    this.portal.manualPayment(message);
    return this;
  }

  run() {
    return this.portal.run();
  }
}

