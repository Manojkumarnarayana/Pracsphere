import type { Page } from "../core/Page";
import type { AutomationResult } from "../core/types";
import { sleep } from "../core/wait";

// A simple single-step login: fill username + password and stop there —
// these portals require a manual CAPTCHA/OTP, so there's no submit button
// to click on the human's behalf.
export type LoginFlowConfig = {
  action: string;
  usernameSelector: string;
  passwordSelector: string;
  waitForSelector?: string;
  fillDelayMs?: number;
};

export async function runLoginFlow(
  page: Page,
  config: LoginFlowConfig,
  credentials: {
    username: string;
    password: string;
  }
): Promise<AutomationResult> {
  try {
    await page.waitForSelector(config.waitForSelector || config.usernameSelector, 30000);

    if (config.fillDelayMs) {
      await sleep(config.fillDelayMs);
    }

    await page.input(config.usernameSelector).fill(credentials.username);
    await sleep(200);
    await page.input(config.passwordSelector).fill(credentials.password);

    return {
      success: true,
      action: config.action,
      message: "Credentials filled — complete CAPTCHA/OTP to login",
      page: page.snapshot()
    };
  } catch (error: any) {
    return {
      success: false,
      action: config.action,
      error: error.message,
      page: page.snapshot()
    };
  }
}
