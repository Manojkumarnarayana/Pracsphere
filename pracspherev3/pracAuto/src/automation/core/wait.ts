export function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export async function waitUntil(
  condition: () => boolean | Promise<boolean>,
  options: {
    timeout?: number;
    interval?: number;
    errorMessage?: string;
  } = {}
): Promise<void> {
  const timeout = options.timeout ?? 15000;
  const interval = options.interval ?? 250;
  const startedAt = Date.now();

  while (Date.now() - startedAt < timeout) {
    const result = await condition();

    if (result) return;

    await sleep(interval);
  }

  throw new Error(options.errorMessage || "waitUntil timeout");
}
