/**
 * Register custom elements with the registry Home Assistant actually uses.
 *
 * HA's frontend replaces `window.customElements` with its own (scoped)
 * registry while it starts up. Extra modules added by integrations can run
 * before that, and an element defined then lands in the browser's original
 * registry, which HA doesn't look in ("Custom element doesn't exist"). So
 * wait until HA has defined `home-assistant`, which happens after the swap,
 * and only then define our elements, reading `window.customElements` afresh.
 */

const READY_TAG = "home-assistant";
const POLL_MS = 50;
const GIVE_UP_MS = 60_000;

export async function whenHomeAssistantReady(): Promise<void> {
  const deadline = Date.now() + GIVE_UP_MS;
  while (!window.customElements.get(READY_TAG) && Date.now() < deadline) {
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
}

export function defineOnce(tag: string, element: CustomElementConstructor): void {
  if (!window.customElements.get(tag)) {
    window.customElements.define(tag, element);
  }
}
