import { ErrorReaderComponent } from "../components/ErrorReader";
import { ManualPauseComponent } from "../components/ManualPause";
import { createPage } from "../core/createPage";
import type { Page } from "../core/Page";
import type { AutomationResult } from "../core/types";
import { nativeSetValue } from "../core/events";
import { sleep } from "../core/wait";
import { DownloadAutomation } from "./DownloadAutomation";
import { FieldAutomation } from "./FieldAutomation";
import { FormAutomation } from "./FormAutomation";
import { TableAutomation } from "./TableAutomation";
import { looksLikeSelector, portalDslSelectors } from "./selectors";
import type { AutomationStep, PortalName, WebsiteLoginInput } from "./types";

type RunState = {
  data: Record<string, unknown>;
  manualPauses: Array<{ type: string; message?: string }>;
  manualReviewCompleted: boolean;
};

export class PortalAutomation {
  private readonly steps: AutomationStep[] = [];

  constructor(private readonly portal: PortalName) {}

  addStep(step: AutomationStep): this {
    this.steps.push(step);
    return this;
  }

  stepCount(): number {
    return this.steps.length;
  }

  hasStepType(type: AutomationStep["type"]): boolean {
    return this.steps.some((step) => step.type === type);
  }

  login(input: WebsiteLoginInput): this {
    return this.addStep({
      type: "login",
      value: input.userID || input.username || "",
      optionText: input.password,
      label: input.tan
    });
  }

  userID(value: string): this {
    return this.addStep({ type: "user-id", value });
  }

  password(value: string): this {
    return this.addStep({ type: "password", value });
  }

  tan(value: string): this {
    return this.addStep({ type: "tan", value });
  }

  goTo(labelOrPath: string): this {
    return this.addStep({ type: "navigate", label: labelOrPath });
  }

  form(formName: string): FormAutomation {
    return new FormAutomation(this, formName);
  }

  field(labelOrSelector: string): FieldAutomation {
    return new FieldAutomation(this, labelOrSelector, "field");
  }

  date(labelOrSelector: string): FieldAutomation {
    return new FieldAutomation(this, labelOrSelector, "date");
  }

  dropdown(labelOrSelector: string): FieldAutomation {
    return new FieldAutomation(this, labelOrSelector, "dropdown");
  }

  radio(groupLabel: string, optionText: string): this {
    return this.addStep({ type: "radio-choose", label: groupLabel, value: optionText });
  }

  checkbox(labelOrSelector: string): this {
    return this.addStep({ type: "checkbox-check", label: labelOrSelector });
  }

  button(text: string): this {
    return this.addStep({ type: "button-click", label: text });
  }

  link(text: string): this {
    return this.addStep({ type: "link-click", label: text });
  }

  upload(label: string, file?: File | string): this {
    return this.addStep({ type: "upload", label, file });
  }

  download(label?: string): this {
    return this.addStep({ type: "download", label });
  }

  downloadControl(label?: string): DownloadAutomation {
    return new DownloadAutomation(this, label);
  }

  table(labelOrSelector?: string): TableAutomation {
    return new TableAutomation(this, labelOrSelector);
  }

  readErrors(): this {
    return this.addStep({ type: "read-errors" });
  }

  readStatus(): this {
    return this.addStep({ type: "read-status" });
  }

  manualCaptcha(message = "Complete CAPTCHA manually, then continue."): this {
    return this.addStep({ type: "manual-captcha", message });
  }

  manualOtp(message = "Enter OTP manually, then continue."): this {
    return this.addStep({ type: "manual-otp", message });
  }

  manualDsc(message = "Complete DSC signing manually, then continue."): this {
    return this.addStep({ type: "manual-dsc", message });
  }

  manualPayment(message = "Complete payment manually, then continue."): this {
    return this.addStep({ type: "manual-payment", message });
  }

  manualReview(message = "Review the page manually before continuing."): this {
    return this.addStep({ type: "manual-review", message });
  }

  wait(ms: number): this {
    return this.addStep({ type: "wait", ms });
  }

  async run(): Promise<AutomationResult> {
    const page = createPage();
    const state: RunState = {
      data: {
        portal: this.portal,
        steps: this.steps.map((step) => step.type)
      },
      manualPauses: [],
      manualReviewCompleted: false
    };

    try {
      for (const step of this.steps) {
        await this.executeStep(page, step, state);
      }

      return {
        success: true,
        action: `dsl-${this.portal}`,
        message: "DSL automation completed. Review portal state before any final submission.",
        data: {
          ...state.data,
          manualPauses: state.manualPauses
        },
        page: page.snapshot()
      };
    } catch (error) {
      return {
        success: false,
        action: `dsl-${this.portal}`,
        error: error instanceof Error ? error.message : String(error),
        data: {
          ...state.data,
          manualPauses: state.manualPauses
        },
        page: page.snapshot()
      };
    }
  }

  private async executeStep(page: Page, step: AutomationStep, state: RunState): Promise<void> {
    const selectors = portalDslSelectors[this.portal];

    switch (step.type) {
      case "login":
        await this.executeLogin(page, step);
        return;
      case "user-id":
        await page.input(selectors.userID).fill(step.value || "");
        return;
      case "password":
        await page.input(selectors.password).fill(step.value || "");
        return;
      case "tan":
        await page.input(selectors.tan || selectors.userID).fill(step.value || "");
        return;
      case "navigate":
        await this.navigate(page, step.label || "");
        return;
      case "form":
        state.data.currentForm = step.formName;
        await this.openFormIfPossible(page, step.formName || "");
        return;
      case "field-fill":
      case "date-fill":
        await this.fillField(page, step.label || "", step.value || "");
        return;
      case "field-select":
      case "dropdown-select":
        await this.selectField(page, step.label || "", step.value || "");
        return;
      case "field-check":
      case "checkbox-check":
        await this.checkField(page, step.label || "");
        return;
      case "field-choose":
      case "radio-choose":
        await this.chooseRadio(page, step.label || "", step.value || "");
        return;
      case "field-clear":
        await this.fillField(page, step.label || "", "");
        return;
      case "field-read":
        await this.readField(page, step.label || "", state);
        return;
      case "button-click":
        await this.clickButton(page, step.label || "", state);
        return;
      case "link-click":
        await page.button(step.label || "", selectors.link).click({ timeout: 15000 });
        return;
      case "upload":
        await this.prepareUpload(page, step.label || "", step.file, state);
        return;
      case "download":
        await this.detectDownload(step.label, state);
        return;
      case "table-find-row":
        await this.findTableRow(page, step.label, step.value || "", state);
        return;
      case "table-click-in-row":
        await this.clickInTableRow(page, step.label, step.value || "", step.optionText || "");
        return;
      case "table-read-rows":
        await this.readTableRows(page, step.label, state);
        return;
      case "table-read-headers":
        await this.readTableHeaders(page, step.label, state);
        return;
      case "read-errors":
        state.data.errors = new ErrorReaderComponent().read();
        return;
      case "read-status":
        state.data.status = this.readStatusText();
        return;
      case "manual-captcha":
      case "manual-otp":
      case "manual-dsc":
      case "manual-payment":
      case "manual-review":
        await this.pause(step, state);
        return;
      case "wait":
        await sleep(step.ms || 0);
        return;
    }
  }

  private async executeLogin(page: Page, step: AutomationStep): Promise<void> {
    const selectors = portalDslSelectors[this.portal];
    const userID = step.value || "";
    const password = step.optionText || "";
    const tan = step.label || "";

    if (tan && selectors.tan) {
      await page.input(selectors.tan).fill(tan);
    }

    if (userID) {
      await page.input(selectors.userID).fill(userID);
    }

    if (this.portal === "incometax") {
      await this.tryClickButton(page, "Continue");
      await sleep(700);
      const passwordCheckbox = document.querySelector<HTMLInputElement>("#passwordCheckBox-input");
      if (passwordCheckbox && !passwordCheckbox.checked) {
        passwordCheckbox.click();
      }
    }

    if (password) {
      await page.input(selectors.password).fill(password);
    }

    if (this.portal === "incometax") {
      await this.tryClickButton(page, "Continue");
    }
  }

  private async navigate(page: Page, labelOrPath: string): Promise<void> {
    if (/^https?:\/\//i.test(labelOrPath) || labelOrPath.startsWith("/")) {
      window.location.href = labelOrPath;
      await sleep(1000);
      return;
    }

    const selectors = portalDslSelectors[this.portal];
    const clicked =
      (await this.tryClickText(page, labelOrPath, selectors.link)) ||
      (await this.tryClickText(page, labelOrPath, selectors.button));

    if (!clicked) {
      throw new Error(`Navigation target not found: ${labelOrPath}`);
    }
  }

  private async openFormIfPossible(page: Page, formName: string): Promise<void> {
    if (!formName) return;
    await this.tryClickText(page, formName, portalDslSelectors[this.portal].link);
  }

  private async fillField(page: Page, labelOrSelector: string, value: string): Promise<void> {
    const element = await this.resolveField(page, labelOrSelector);
    if (element instanceof HTMLInputElement || element instanceof HTMLTextAreaElement) {
      element.focus();
      nativeSetValue(element, value);
      return;
    }

    if (element instanceof HTMLSelectElement) {
      this.setSelectValue(element, value);
      return;
    }

    throw new Error(`Field is not fillable: ${labelOrSelector}`);
  }

  private async selectField(page: Page, labelOrSelector: string, value: string): Promise<void> {
    const element = await this.resolveField(page, labelOrSelector, "select");
    if (!(element instanceof HTMLSelectElement)) {
      throw new Error(`Dropdown not found: ${labelOrSelector}`);
    }
    this.setSelectValue(element, value);
  }

  private async checkField(page: Page, labelOrSelector: string): Promise<void> {
    const element = await this.resolveField(page, labelOrSelector, "checkbox");
    if (!(element instanceof HTMLInputElement)) {
      throw new Error(`Checkbox not found: ${labelOrSelector}`);
    }
    if (!element.checked) {
      element.click();
      element.dispatchEvent(new Event("change", { bubbles: true }));
    }
  }

  private async chooseRadio(page: Page, groupLabel: string, optionText: string): Promise<void> {
    const byLabel = this.findControlByLabel(optionText, "input[type='radio']");
    if (byLabel instanceof HTMLInputElement) {
      byLabel.click();
      byLabel.dispatchEvent(new Event("change", { bubbles: true }));
      return;
    }

    const radios = Array.from(document.querySelectorAll<HTMLInputElement>("input[type='radio']"));
    const radio = radios.find((item) => {
      const nearby = item.closest("label, div, li, tr")?.textContent || "";
      return nearby.toLowerCase().includes(optionText.toLowerCase());
    });

    if (!radio) {
      throw new Error(`Radio option not found: ${groupLabel} / ${optionText}`);
    }

    radio.click();
    radio.dispatchEvent(new Event("change", { bubbles: true }));
  }

  private async readField(page: Page, labelOrSelector: string, state: RunState): Promise<void> {
    const element = await this.resolveField(page, labelOrSelector);
    const value =
      element instanceof HTMLInputElement ||
      element instanceof HTMLTextAreaElement ||
      element instanceof HTMLSelectElement
        ? element.value
        : element.textContent || "";

    state.data.fieldReads = {
      ...(state.data.fieldReads as Record<string, string> | undefined),
      [labelOrSelector]: value.trim()
    };
  }

  private async clickButton(page: Page, text: string, state: RunState): Promise<void> {
    if (this.isSensitiveButton(text) && !state.manualReviewCompleted) {
      throw new Error(`Manual review is required before clicking sensitive button: ${text}`);
    }

    await page.button(text, portalDslSelectors[this.portal].button).click({
      timeout: 15000,
      requireEnabled: true
    });
  }

  private async tryClickButton(page: Page, text: string): Promise<boolean> {
    return await this.tryClickText(page, text, portalDslSelectors[this.portal].button);
  }

  private async tryClickText(page: Page, text: string, selector: string): Promise<boolean> {
    try {
      await page.button(text, selector).click({ timeout: 1500, requireEnabled: true });
      return true;
    } catch {
      return false;
    }
  }

  private async prepareUpload(
    page: Page,
    label: string,
    file: File | string | undefined,
    state: RunState
  ): Promise<void> {
    const input = await this.resolveField(page, label, "file");
    state.data.uploads = [
      ...((state.data.uploads as unknown[]) || []),
      {
        label,
        file: typeof file === "string" ? file : file?.name,
        inputName: input.getAttribute("name") || input.id || null,
        manualSelectionRequired: true
      }
    ];
    alert(`[PracBrow2] Select upload file manually for: ${label}`);
  }

  private async detectDownload(label: string | undefined, state: RunState): Promise<void> {
    state.data.downloads = [
      ...((state.data.downloads as unknown[]) || []),
      {
        label: label || "download",
        detectedAt: new Date().toISOString(),
        metadataOnly: true
      }
    ];
  }

  private async findTableRow(
    page: Page,
    labelOrSelector: string | undefined,
    text: string,
    state: RunState
  ): Promise<void> {
    const table = await this.resolveTable(page, labelOrSelector);
    const row = Array.from(table.querySelectorAll<HTMLTableRowElement>("tbody tr, tr")).find((item) =>
      (item.innerText || item.textContent || "").toLowerCase().includes(text.toLowerCase())
    );

    state.data.tableRowFound = Boolean(row);
    if (!row) {
      throw new Error(`Table row not found: ${text}`);
    }
  }

  private async clickInTableRow(
    page: Page,
    labelOrSelector: string | undefined,
    rowText: string,
    buttonText: string
  ): Promise<void> {
    const table = await this.resolveTable(page, labelOrSelector);
    const row = Array.from(table.querySelectorAll<HTMLTableRowElement>("tbody tr, tr")).find((item) =>
      (item.innerText || item.textContent || "").toLowerCase().includes(rowText.toLowerCase())
    );

    if (!row) {
      throw new Error(`Table row not found: ${rowText}`);
    }

    const button = Array.from(row.querySelectorAll<HTMLElement>("button, a, input[type='button']")).find((item) =>
      (item.innerText || item.textContent || item.getAttribute("value") || "")
        .toLowerCase()
        .includes(buttonText.toLowerCase())
    );

    if (!button) {
      throw new Error(`Button not found in row: ${buttonText}`);
    }

    button.click();
  }

  private async readTableRows(
    page: Page,
    labelOrSelector: string | undefined,
    state: RunState
  ): Promise<void> {
    const table = await this.resolveTable(page, labelOrSelector);
    state.data.tableRows = Array.from(table.querySelectorAll<HTMLTableRowElement>("tbody tr, tr"))
      .map((row) => (row.innerText || row.textContent || "").trim())
      .filter(Boolean);
  }

  private async readTableHeaders(
    page: Page,
    labelOrSelector: string | undefined,
    state: RunState
  ): Promise<void> {
    const table = await this.resolveTable(page, labelOrSelector);
    state.data.tableHeaders = Array.from(table.querySelectorAll<HTMLTableCellElement>("th"))
      .map((cell) => (cell.innerText || cell.textContent || "").trim())
      .filter(Boolean);
  }

  private readStatusText() {
    const selectors = portalDslSelectors[this.portal].status;
    const text = selectors
      .flatMap((selector) => Array.from(document.querySelectorAll<HTMLElement>(selector)))
      .map((element) => (element.innerText || element.textContent || "").trim())
      .find(Boolean);

    return {
      text: text || document.body.innerText.slice(0, 1000),
      url: window.location.href,
      title: document.title
    };
  }

  private async pause(step: AutomationStep, state: RunState): Promise<void> {
    const manual = new ManualPauseComponent();
    const message = step.message;

    if (step.type === "manual-captcha") await manual.captcha(message);
    if (step.type === "manual-otp") await manual.otp(message);
    if (step.type === "manual-dsc") await manual.dsc(message);
    if (step.type === "manual-payment") await manual.payment(message);
    if (step.type === "manual-review") {
      await manual.general(message);
      state.manualReviewCompleted = true;
    }

    state.manualPauses.push({
      type: step.type.replace("manual-", "").toUpperCase(),
      message
    });
  }

  private async resolveField(
    page: Page,
    labelOrSelector: string,
    preferred?: "select" | "checkbox" | "file"
  ): Promise<HTMLElement> {
    if (looksLikeSelector(labelOrSelector)) {
      return await page.locator(labelOrSelector).element({ timeout: 15000 });
    }

    const preferredSelector =
      preferred === "select"
        ? "select"
        : preferred === "checkbox"
          ? "input[type='checkbox']"
          : preferred === "file"
            ? "input[type='file']"
            : "input, textarea, select";

    const byLabel = this.findControlByLabel(labelOrSelector, preferredSelector);
    if (byLabel) return byLabel;

    const byAttributes = this.findControlByAttributes(labelOrSelector, preferredSelector);
    if (byAttributes) return byAttributes;

    return await page.byLabel(labelOrSelector).element({ timeout: 15000 });
  }

  private findControlByLabel(labelText: string, selector: string): HTMLElement | null {
    const labels = Array.from(document.querySelectorAll<HTMLLabelElement>("label"));
    const label = labels.find((item) =>
      (item.innerText || item.textContent || "").toLowerCase().includes(labelText.toLowerCase())
    );

    if (!label) return null;

    const forId = label.getAttribute("for");
    if (forId) {
      const target = document.getElementById(forId);
      if (target && target.matches(selector)) return target;
    }

    return label.querySelector<HTMLElement>(selector) || label.closest("div, tr, li")?.querySelector<HTMLElement>(selector) || null;
  }

  private findControlByAttributes(labelText: string, selector: string): HTMLElement | null {
    const target = labelText.toLowerCase();
    const controls = Array.from(document.querySelectorAll<HTMLElement>(selector));

    return (
      controls.find((item) => {
        const values = [
          item.getAttribute("aria-label"),
          item.getAttribute("placeholder"),
          item.getAttribute("name"),
          item.getAttribute("id"),
          item.getAttribute("title")
        ];

        return values.some((value) => value?.toLowerCase().includes(target));
      }) || null
    );
  }

  private async resolveTable(page: Page, labelOrSelector?: string): Promise<HTMLTableElement> {
    if (labelOrSelector && looksLikeSelector(labelOrSelector)) {
      return (await page.locator(labelOrSelector).element({ timeout: 15000 })) as HTMLTableElement;
    }

    const tables = Array.from(document.querySelectorAll<HTMLTableElement>("table"));
    if (!labelOrSelector) {
      const first = tables[0];
      if (!first) throw new Error("No table found");
      return first;
    }

    const table = tables.find((item) => {
      const context = item.closest("section, div, form")?.textContent || item.textContent || "";
      return context.toLowerCase().includes(labelOrSelector.toLowerCase());
    });

    if (!table) throw new Error(`Table not found: ${labelOrSelector}`);
    return table;
  }

  private setSelectValue(select: HTMLSelectElement, value: string): void {
    const option = Array.from(select.options).find(
      (item) =>
        item.value.toLowerCase() === value.toLowerCase() ||
        item.text.toLowerCase().includes(value.toLowerCase())
    );

    select.value = option?.value || value;
    select.dispatchEvent(new Event("input", { bubbles: true }));
    select.dispatchEvent(new Event("change", { bubbles: true }));
  }

  private isSensitiveButton(text: string): boolean {
    return /\b(pay|payment|dsc|sign|final|confirm|file form|submit form)\b/i.test(text);
  }
}
