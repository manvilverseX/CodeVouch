/**
 * The visitor's own Gemini key. It stays in this browser tab (sessionStorage) and is sent only with
 * live runs and key checks, so closing the tab forgets it.
 */
const STORAGE_NAME = 'codevouch.gemini-key';

export function readApiKey(): string {
  try {
    return window.sessionStorage.getItem(STORAGE_NAME) ?? '';
  } catch {
    return ''; // Storage is blocked: the key then lives only until the page is reloaded.
  }
}

export function storeApiKey(key: string): void {
  try {
    if (key) window.sessionStorage.setItem(STORAGE_NAME, key);
    else window.sessionStorage.removeItem(STORAGE_NAME);
  } catch {
    // Nothing to do: the key is still held in memory.
  }
}

/** "AIza…x9Qk": enough to recognise the key, not enough to use it. */
export const maskApiKey = (key: string) => `${key.slice(0, 4)}…${key.slice(-4)}`;
