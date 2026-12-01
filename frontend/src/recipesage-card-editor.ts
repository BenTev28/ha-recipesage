/** Visual editor for the RecipeSage card. */
import { LitElement, html } from "lit";
import { customElement, property, state } from "lit/decorators.js";

import type { HomeAssistant, RecipeSageCardConfig } from "./types";

const SCHEMA = [{ name: "title", selector: { text: {} } }];

@customElement("recipesage-card-editor")
export class RecipeSageCardEditor extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @state() private config?: RecipeSageCardConfig;

  setConfig(config: RecipeSageCardConfig): void {
    this.config = config;
  }

  protected render() {
    return html`
      <ha-form
        .hass=${this.hass}
        .data=${this.config}
        .schema=${SCHEMA}
        .computeLabel=${() => "Title"}
        @value-changed=${this.valueChanged}
      ></ha-form>
    `;
  }

  private valueChanged(ev: CustomEvent<{ value: RecipeSageCardConfig }>): void {
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config: ev.detail.value } }));
  }
}
