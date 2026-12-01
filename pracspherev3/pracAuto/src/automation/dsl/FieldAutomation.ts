import type { PortalAutomation } from "./PortalAutomation";
import type { AutomationStep } from "./types";

export class FieldAutomation {
  constructor(
    private readonly portal: PortalAutomation,
    private readonly labelOrSelector: string,
    private readonly kind: "field" | "date" | "dropdown" = "field"
  ) {}

  fill(value: string): PortalAutomation {
    this.portal.addStep({
      type: this.kind === "date" ? "date-fill" : "field-fill",
      label: this.labelOrSelector,
      value
    });
    return this.portal;
  }

  select(value: string): PortalAutomation {
    const step: AutomationStep = {
      type: this.kind === "dropdown" ? "dropdown-select" : "field-select",
      label: this.labelOrSelector,
      value
    };
    this.portal.addStep(step);
    return this.portal;
  }

  check(): PortalAutomation {
    this.portal.addStep({
      type: "field-check",
      label: this.labelOrSelector
    });
    return this.portal;
  }

  choose(value: string): PortalAutomation {
    this.portal.addStep({
      type: "field-choose",
      label: this.labelOrSelector,
      value
    });
    return this.portal;
  }

  clear(): PortalAutomation {
    this.portal.addStep({
      type: "field-clear",
      label: this.labelOrSelector
    });
    return this.portal;
  }

  read(): PortalAutomation {
    this.portal.addStep({
      type: "field-read",
      label: this.labelOrSelector
    });
    return this.portal;
  }
}

