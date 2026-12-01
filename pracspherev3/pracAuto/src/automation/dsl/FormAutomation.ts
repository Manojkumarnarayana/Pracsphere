import { FieldAutomation } from "./FieldAutomation";
import type { PortalAutomation } from "./PortalAutomation";

function toLabel(key: string): string {
  return key
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

export class FormAutomation {
  constructor(
    private readonly portal: PortalAutomation,
    private readonly formName: string
  ) {
    this.portal.addStep({ type: "form", formName });
  }

  field(labelOrSelector: string): FieldAutomation {
    return new FieldAutomation(this.portal, labelOrSelector, "field");
  }

  date(labelOrSelector: string): FieldAutomation {
    return new FieldAutomation(this.portal, labelOrSelector, "date");
  }

  dropdown(labelOrSelector: string): FieldAutomation {
    return new FieldAutomation(this.portal, labelOrSelector, "dropdown");
  }

  fill(values: Record<string, string | number | boolean | null | undefined>): FormAutomation {
    Object.entries(values).forEach(([key, value]) => {
      if (value === null || value === undefined) return;

      const label = toLabel(key);
      if (/date/i.test(key)) {
        this.date(label).fill(String(value));
      } else if (typeof value === "boolean") {
        if (value) this.checkbox(label);
      } else {
        this.field(label).fill(String(value));
      }
    });

    return this;
  }

  attachments(files: Record<string, File | string | null | undefined>): FormAutomation {
    Object.entries(files).forEach(([key, file]) => {
      if (!file) return;
      this.upload(toLabel(key), file);
    });

    return this;
  }

  check(buttonText = "Check Form"): FormAutomation {
    this.button(buttonText);
    return this;
  }

  pauseForReview(message?: string): FormAutomation {
    this.manualReview(message);
    return this;
  }

  radio(groupLabel: string, optionText: string): PortalAutomation {
    return this.portal.radio(groupLabel, optionText);
  }

  checkbox(labelOrSelector: string): PortalAutomation {
    return this.portal.checkbox(labelOrSelector);
  }

  upload(label: string, file?: File | string): PortalAutomation {
    return this.portal.upload(label, file);
  }

  button(text: string): PortalAutomation {
    return this.portal.button(text);
  }

  readErrors(): PortalAutomation {
    return this.portal.readErrors();
  }

  manualReview(message?: string): PortalAutomation {
    return this.portal.manualReview(message);
  }

  run() {
    return this.portal.run();
  }

  get name(): string {
    return this.formName;
  }
}
