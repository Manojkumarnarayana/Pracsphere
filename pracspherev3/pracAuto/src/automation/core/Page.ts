import { Locator } from "./Locator";
import { findElementByText } from "./dom";
import { sleep, waitUntil } from "./wait";
import type { AutomationResult, SmartSubmitOptions } from "./types";

export class Page {
  locator(selector: string): Locator {
    return new Locator({ selector });
  }

  text(text: string, exact = false): Locator {
    return new Locator({ text, exact });
  }

  button(text: string, selector = "button", exact = false): Locator {
    return new Locator({ selector, text, exact });
  }

  input(selector: string): Locator {
    return new Locator({ selector });
  }

  checkbox(selector: string): Locator {
    return new Locator({ selector });
  }

  byLabel(labelText: string): Locator {
    const label = Array.from(document.querySelectorAll("label")).find((item) =>
      item.textContent?.toLowerCase().includes(labelText.toLowerCase())
    );

    if (!label) {
      return new Locator({ selector: `[data-pracbrow-missing-label="${labelText}"]` });
    }

    const forId = label.getAttribute("for");

    if (forId) {
      return new Locator({ selector: `#${CSS.escape(forId)}` });
    }

    const input = label.closest("div")?.querySelector("input, textarea, select");

    if (input) {
      const htmlInput = input as HTMLElement;
      const id = htmlInput.id || `pracbrow-auto-${Date.now()}`;

      htmlInput.id = id;

      return new Locator({ selector: `#${CSS.escape(id)}` });
    }

    return new Locator({ selector: `[data-pracbrow-missing-label="${labelText}"]` });
  }

  hasText(text: string): boolean {
    return document.body.innerText.toLowerCase().includes(text.toLowerCase());
  }

  urlIncludes(value: string): boolean {
    return window.location.href.includes(value) || window.location.hash.includes(value);
  }

  snapshot() {
    return {
      url: window.location.href,
      title: document.title,
      textPreview: document.body.innerText.slice(0, 500)
    };
  }

  async waitForSelector(selector: string, timeout = 15000): Promise<HTMLElement> {
    let element: HTMLElement | null = null;

    await waitUntil(
      () => {
        element = document.querySelector(selector) as HTMLElement | null;
        return !!element;
      },
      {
        timeout,
        errorMessage: `Selector not found: ${selector}`
      }
    );

    return element as unknown as HTMLElement;
  }

  async waitForText(text: string, timeout = 15000): Promise<void> {
    await waitUntil(
      () => this.hasText(text),
      {
        timeout,
        errorMessage: `Text not found: ${text}`
      }
    );
  }

  async smartSubmit(options: SmartSubmitOptions): Promise<AutomationResult> {
    const maxRetries = options.maxRetries ?? 3;
    const waitAfterClick = options.waitAfterClick ?? 3000;
    const checkInterval = options.checkInterval ?? 500;

    for (let attempt = 1; attempt <= maxRetries; attempt++) {
      if (options.onBeforeClick) {
        await options.onBeforeClick(attempt);
      }

      try {
        await this.button(
          options.buttonText,
          options.buttonSelector || "button"
        ).click({
          timeout: options.clickTimeout ?? 5000,
          requireEnabled: true
        });
      } catch (error: any) {
        return {
          success: false,
          action: "smartSubmit",
          error: error.message,
          page: this.snapshot()
        };
      }

      if (options.onAfterClick) {
        await options.onAfterClick(attempt);
      }

      const startedAt = Date.now();

      while (Date.now() - startedAt < waitAfterClick) {
        await sleep(checkInterval);

        if (options.errorWhen) {
          const errorMessage = await options.errorWhen();

          if (errorMessage) {
            return {
              success: false,
              action: "smartSubmit",
              error: errorMessage,
              page: this.snapshot()
            };
          }
        }

        if (options.successWhen && (await options.successWhen())) {
          return {
            success: true,
            action: "smartSubmit",
            message: "Submit success",
            data: { attempt },
            page: this.snapshot()
          };
        }

        if (options.processingWhen && (await options.processingWhen())) {
          continue;
        }
      }
    }

    return {
      success: false,
      action: "smartSubmit",
      error: "Smart submit timed out after maximum retries",
      page: this.snapshot()
    };
  }

  findButtonNow(text: string, selector = "button") {
    return findElementByText({
      selector,
      text,
      requireVisible: false,
      requireEnabled: false
    });
  }
}
