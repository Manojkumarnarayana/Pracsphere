import type { Page } from "../core/Page";

export class FileUploadComponent {
  constructor(private readonly page: Page, private readonly selector: string) {}

  async attach(filePath: string): Promise<HTMLInputElement> {
    const input = (await this.page.locator(this.selector).element()) as HTMLInputElement;
    console.info("[PracBrow2] File upload pause point:", filePath);
    input.dispatchEvent(new Event("change", { bubbles: true }));
    return input;
  }
}

