import type { Page } from "../core/Page";

export class TableComponent {
  constructor(private readonly page: Page, private readonly selector: string) {}

  async rows(): Promise<HTMLTableRowElement[]> {
    const table = await this.page.locator(this.selector).element();
    return Array.from(table.querySelectorAll<HTMLTableRowElement>("tbody tr, tr"));
  }
}

