/** Tiny window-level bus for cross-component UI signals (toasts, prompt focus). */

const TOAST = "studio:toast";
const FOCUS_PROMPT = "studio:focus-prompt";

export function emitToast(message: string): void {
  window.dispatchEvent(new CustomEvent<string>(TOAST, { detail: message }));
}

export function onToast(listener: (message: string) => void): () => void {
  const handler = (e: Event) => listener((e as CustomEvent<string>).detail);
  window.addEventListener(TOAST, handler);
  return () => window.removeEventListener(TOAST, handler);
}

let promptFocusPending = false;

/** Asks the Inbox prompt to take focus. Remembered until a prompt mounts to receive it. */
export function requestPromptFocus(): void {
  promptFocusPending = true;
  window.dispatchEvent(new Event(FOCUS_PROMPT));
}

/** Returns true once per request, so a freshly mounted prompt can claim a pending focus. */
export function consumePromptFocus(): boolean {
  const pending = promptFocusPending;
  promptFocusPending = false;
  return pending;
}

export function onPromptFocus(listener: () => void): () => void {
  window.addEventListener(FOCUS_PROMPT, listener);
  return () => window.removeEventListener(FOCUS_PROMPT, listener);
}
