import { textMatches } from "./text";

export function isVisible(element: Element): boolean {
  const htmlElement = element as HTMLElement;
  const style = window.getComputedStyle(htmlElement);

  return (
    style.display !== "none" &&
    style.visibility !== "hidden" &&
    style.opacity !== "0" &&
    htmlElement.offsetParent !== null
  );
}

export function isEnabled(element: Element): boolean {
  const htmlElement = element as HTMLButtonElement | HTMLInputElement;

  return !htmlElement.disabled && !htmlElement.hasAttribute("disabled");
}

export function getElementText(element: Element): string {
  return (
    (element as HTMLElement).innerText ||
    element.textContent ||
    ""
  ).trim();
}

export function findElementByText({
  selector = "*",
  text,
  exact = false,
  requireVisible = false,
  requireEnabled = false
}: {
  selector?: string;
  text: string;
  exact?: boolean;
  requireVisible?: boolean;
  requireEnabled?: boolean;
}): HTMLElement | null {
  const elements = Array.from(document.querySelectorAll(selector));

  const found = elements.find((element) => {
    if (requireVisible && !isVisible(element)) return false;
    if (requireEnabled && !isEnabled(element)) return false;

    return textMatches(getElementText(element), text, exact);
  });

  return (found as HTMLElement) || null;
}
