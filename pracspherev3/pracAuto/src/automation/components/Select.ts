import type { Page } from "../core/Page";

export class SelectComponent {
  constructor(private readonly page: Page, private readonly selector: string) {}

  async select(value: string): Promise<HTMLSelectElement> {
    const element = (await this.page.locator(this.selector).element()) as HTMLSelectElement;
    element.value = value;
    element.dispatchEvent(new Event("input", { bubbles: true }));
    element.dispatchEvent(new Event("change", { bubbles: true }));
    return element;
  }
}

