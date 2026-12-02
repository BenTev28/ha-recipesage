/**
 * Visual editor for the RecipeSage card. The view is chosen here, in edit
 * mode; viewers can filter within a view but not switch it.
 */
import { LitElement, html } from "lit";
import { property, state } from "lit/decorators.js";

import type { HomeAssistant, RecipeSageCardConfig } from "./types";

const LABELS: Record<string, string> = {
  title: "Title",
  view: "Show",
  entry_id: "Account",
  label: "Start with label",
};

export function editorSchema(config: RecipeSageCardConfig) {
  const schema: Record<string, unknown>[] = [
    { name: "title", selector: { text: {} } },
    {
      name: "view",
      selector: {
        select: {
          mode: "dropdown",
          options: [
            { value: "overview", label: "Connected accounts" },
            { value: "recipes", label: "Recipes" },
          ],
        },
      },
    },
  ];
  if ((config.view ?? "overview") === "recipes") {
    schema.push(
      { name: "entry_id", selector: { config_entry: { integration: "recipesage" } } },
      { name: "label", selector: { text: {} } },
    );
  }
  return schema;
}

export class RecipeSageCardEditor extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @state() private config?: RecipeSageCardConfig;

  setConfig(config: RecipeSageCardConfig): void {
    this.config = config;
  }

  protected render() {
    if (!this.config) return html``;
    return html`
      <ha-form
        .hass=${this.hass}
        .data=${{ view: "overview", ...this.config }}
        .schema=${editorSchema(this.config)}
        .computeLabel=${(s: { name: string }) => LABELS[s.name] ?? s.name}
        @value-changed=${this.valueChanged}
      ></ha-form>
    `;
  }

  private valueChanged(ev: CustomEvent<{ value: RecipeSageCardConfig }>): void {
    const config = { ...ev.detail.value };
    // Drop empty values so the YAML stays tidy.
    for (const key of Object.keys(config) as (keyof RecipeSageCardConfig)[]) {
      if (config[key] === "" || config[key] === undefined) delete config[key];
    }
    if (config.view === "overview") delete config.view;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
  }
}
