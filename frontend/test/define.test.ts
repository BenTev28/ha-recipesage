import { afterEach, expect, it, vi } from "vitest";

import { defineOnce, whenHomeAssistantReady } from "../src/define";

afterEach(() => {
  vi.useRealTimers();
});

it("waits for Home Assistant's registry before defining", async () => {
  // Simulate HA swapping in its own registry after our module has loaded.
  const original = window.customElements;
  const definitions = new Map<string, CustomElementConstructor>();
  const haRegistry = {
    get: (tag: string) => definitions.get(tag),
    define: (tag: string, ctor: CustomElementConstructor) => void definitions.set(tag, ctor),
  } as unknown as CustomElementRegistry;
  const swap = () => Object.defineProperty(window, "customElements", { value: haRegistry, configurable: true });
  const restore = () => Object.defineProperty(window, "customElements", { value: original, configurable: true });

  Object.defineProperty(window, "customElements", {
    value: { get: () => undefined, define: () => {} } as unknown as CustomElementRegistry,
    configurable: true,
  });
  try {
    const ready = whenHomeAssistantReady();
    let done = false;
    void ready.then(() => (done = true));
    await new Promise((r) => setTimeout(r, 120));
    expect(done).toBe(false);

    swap();
    definitions.set("home-assistant", class extends HTMLElement {});
    await ready;

    class Probe extends HTMLElement {}
    defineOnce("rs-probe", Probe);
    expect(definitions.get("rs-probe")).toBe(Probe);
    defineOnce("rs-probe", class extends HTMLElement {}); // a second load is harmless
    expect(definitions.get("rs-probe")).toBe(Probe);
  } finally {
    restore();
  }
});
