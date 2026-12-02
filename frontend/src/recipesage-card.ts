/**
 * RecipeSage card.
 *
 * One card type; each card's `view` (chosen in the card editor) decides what
 * it shows, so different views can sit side by side (docs/decisions/0005).
 * It talks only to the integration's `recipesage/...` websocket commands,
 * never to RecipeSage, so it never sees credentials.
 */
import { LitElement, css, html, nothing } from "lit";
import { property, state } from "lit/decorators.js";

import { RecipeSageCardEditor } from "./recipesage-card-editor";
import { defineOnce, whenHomeAssistantReady } from "./define";
import { RecipeSageMealPlanView } from "./meal-plan-view";
import { RecipeSageRecipesView } from "./recipes-view";
import { RecipeSageShoppingListView } from "./shopping-list-view";
import type { Account, HomeAssistant, RecipeSageCardConfig } from "./types";

export class RecipeSageCard extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @state() private config?: RecipeSageCardConfig;
  @state() private accounts?: Account[];
  @state() private error?: string;

  private loading = false;

  static getConfigElement(): HTMLElement {
    return document.createElement("recipesage-card-editor");
  }

  static getStubConfig(): Partial<RecipeSageCardConfig> {
    return {};
  }

  setConfig(config: RecipeSageCardConfig): void {
    if (!config) throw new Error("Invalid configuration");
    this.config = config;
  }

  getCardSize(): number {
    return this.view === "overview" ? 2 : 8;
  }

  private get view() {
    return this.config?.view ?? "overview";
  }

  protected updated(changed: Map<string, unknown>): void {
    if (this.view !== "overview") return;
    if (changed.has("hass") && this.hass && this.accounts === undefined && !this.loading) {
      void this.loadAccounts();
    }
  }

  async loadAccounts(): Promise<void> {
    if (!this.hass) return;
    this.loading = true;
    try {
      this.accounts = await this.hass.callWS<Account[]>({ type: "recipesage/accounts" });
      this.error = undefined;
    } catch {
      this.error = "Could not load RecipeSage accounts. Is the integration set up?";
    } finally {
      this.loading = false;
    }
  }

  protected render() {
    if (!this.config) return nothing;
    return html`
      <ha-card .header=${this.config.title ?? "RecipeSage"}>
        <div class="content">${this.renderBody()}</div>
      </ha-card>
    `;
  }

  private renderBody() {
    if (this.view === "recipes") {
      return html`<recipesage-recipes-view .hass=${this.hass} .config=${this.config}></recipesage-recipes-view>`;
    }
    if (this.view === "shopping_list") {
      return html`<recipesage-shopping-list-view .hass=${this.hass} .config=${this.config}></recipesage-shopping-list-view>`;
    }
    if (this.view === "meal_plan") {
      return html`<recipesage-meal-plan-view .hass=${this.hass} .config=${this.config}></recipesage-meal-plan-view>`;
    }
    if (this.error) return html`<p class="error">${this.error}</p>`;
    if (this.accounts === undefined) return html`<p>Loading…</p>`;
    if (this.accounts.length === 0) return html`<p>No RecipeSage accounts are set up yet.</p>`;
    return html`
      <ul>
        ${this.accounts.map(
          (account) => html`
            <li>
              <span class="name">${account.title}</span>
              <span class="status ${account.loaded ? "ok" : "problem"}"
                >${account.loaded ? "Connected" : "Not connected"}</span
              >
            </li>
          `,
        )}
      </ul>
    `;
  }

  static styles = css`
    .content {
      padding: 0 16px 16px;
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    li {
      display: flex;
      justify-content: space-between;
      padding: 4px 0;
    }
    .status.ok {
      color: var(--success-color);
    }
    .status.problem,
    .error {
      color: var(--error-color);
    }
  `;
}

declare global {
  interface Window {
    customCards?: Array<{ type: string; name: string; description: string; preview?: boolean }>;
  }
  interface HTMLElementTagNameMap {
    "recipesage-card": RecipeSageCard;
    "recipesage-recipes-view": RecipeSageRecipesView;
    "recipesage-shopping-list-view": RecipeSageShoppingListView;
    "recipesage-meal-plan-view": RecipeSageMealPlanView;
  }
}

void whenHomeAssistantReady().then(() => {
  defineOnce("recipesage-card-editor", RecipeSageCardEditor);
  defineOnce("recipesage-recipes-view", RecipeSageRecipesView);
  defineOnce("recipesage-shopping-list-view", RecipeSageShoppingListView);
  defineOnce("recipesage-meal-plan-view", RecipeSageMealPlanView);
  defineOnce("recipesage-card", RecipeSageCard);
});

window.customCards = window.customCards ?? [];
if (!window.customCards.some((card) => card.type === "recipesage-card")) {
  window.customCards.push({
    type: "recipesage-card",
    name: "RecipeSage",
    description: "Recipes, shopping lists and meal plans from RecipeSage.",
  });
}
