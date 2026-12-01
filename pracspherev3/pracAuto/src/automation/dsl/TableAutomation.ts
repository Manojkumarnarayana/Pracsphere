import type { PortalAutomation } from "./PortalAutomation";

export class TableAutomation {
  constructor(
    private readonly portal: PortalAutomation,
    private readonly labelOrSelector?: string
  ) {}

  findRowByText(text: string): PortalAutomation {
    this.portal.addStep({
      type: "table-find-row",
      label: this.labelOrSelector,
      value: text
    });
    return this.portal;
  }

  clickInRow(rowText: string, buttonText: string): PortalAutomation {
    this.portal.addStep({
      type: "table-click-in-row",
      label: this.labelOrSelector,
      value: rowText,
      optionText: buttonText
    });
    return this.portal;
  }

  readRows(): PortalAutomation {
    this.portal.addStep({
      type: "table-read-rows",
      label: this.labelOrSelector
    });
    return this.portal;
  }

  readHeaders(): PortalAutomation {
    this.portal.addStep({
      type: "table-read-headers",
      label: this.labelOrSelector
    });
    return this.portal;
  }
}

