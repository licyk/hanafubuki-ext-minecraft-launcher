import * as frame from "@hanafubuki/extension-sdk/frame";
import type { FrameError } from "@hanafubuki/extension-sdk/frame";

export function describeFailure(error: unknown): string {
  const failure = error as Partial<FrameError>;
  if (failure?.message) return `${failure.kind ?? "failed"}: ${failure.message}`;
  return String(error);
}

export async function call<T>(method: string, params: Record<string, unknown> = {}): Promise<T> {
  return frame.call<T>(method, params) as Promise<T>;
}

export async function attempt<T>(method: string, params: Record<string, unknown> = {}): Promise<{
  value: T | null;
  error: string;
}> {
  try {
    return { value: await call<T>(method, params), error: "" };
  } catch (error) {
    return { value: null, error: describeFailure(error) };
  }
}

export { frame };
