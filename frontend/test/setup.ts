// Stand in for Home Assistant's frontend: the card waits for this element
// before defining itself (see src/define.ts).
if (!customElements.get("home-assistant")) {
  customElements.define("home-assistant", class extends HTMLElement {});
}
