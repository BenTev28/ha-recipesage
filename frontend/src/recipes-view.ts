/**
 * Recipes view: browse the account's (or a friend's) recipes and read one.
 * Read-only: there is no way to add, edit or delete recipes here.
 */
import { LitElement, css, html, nothing } from "lit";
import { property, state } from "lit/decorators.js";

import type { HomeAssistant, Recipe, RecipeList, RecipeSageCardConfig, RecipeSources } from "./types";

const MINE = "mine";
const SEARCH_DELAY_MS = 250;

/** RecipeSage marks section headers in ingredients and directions as `[Header]`. */
export function sectionHeader(line: string): string | undefined {
  const match = /^\[(.+)\]$/.exec(line.trim());
  return match ? match[1] : undefined;
}

export class RecipeSageRecipesView extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @property({ attribute: false }) config?: RecipeSageCardConfig;

  @state() private sources?: RecipeSources;
  @state() private list?: RecipeList;
  @state() private recipe?: Recipe;
  @state() private source = MINE;
  @state() private label = "";
  @state() private query = "";
  @state() private error?: string;
  @state() private busy = false;

  private started = false;
  private searchTimer?: ReturnType<typeof setTimeout>;
  private request = 0;

  protected updated(changed: Map<string, unknown>): void {
    if ((changed.has("hass") || changed.has("config")) && this.hass && this.config && !this.started) {
      this.started = true;
      this.source = this.config.source ?? MINE;
      this.label = this.config.label ?? "";
      void this.load();
    }
  }

  private get entryId(): string | undefined {
    return this.config?.entry_id || this.sources?.entry_id;
  }

  async load(): Promise<void> {
    if (!this.hass) return;
    try {
      this.sources = await this.hass.callWS<RecipeSources>({
        type: "recipesage/recipes/sources",
        ...(this.config?.entry_id ? { entry_id: this.config.entry_id } : {}),
      });
      await this.loadList();
    } catch (err) {
      this.error = errorText(err, "Could not load recipes.");
    }
  }

  async loadList(): Promise<void> {
    if (!this.hass) return;
    const request = ++this.request;
    this.busy = true;
    try {
      const list = await this.hass.callWS<RecipeList>({
        type: "recipesage/recipes/list",
        entry_id: this.entryId,
        source: this.source,
        ...(this.label ? { label: this.label } : {}),
        ...(this.query ? { query: this.query } : {}),
      });
      // Ignore answers to requests that a newer filter has replaced.
      if (request === this.request) {
        this.list = list;
        this.error = undefined;
      }
    } catch (err) {
      if (request === this.request) this.error = errorText(err, "Could not load recipes.");
    } finally {
      if (request === this.request) this.busy = false;
    }
  }

  async open(recipeId: string): Promise<void> {
    if (!this.hass) return;
    this.busy = true;
    try {
      this.recipe = await this.hass.callWS<Recipe>({
        type: "recipesage/recipes/get",
        entry_id: this.entryId,
        recipe_id: recipeId,
      });
      this.error = undefined;
    } catch (err) {
      this.error = errorText(err, "Could not open that recipe.");
    } finally {
      this.busy = false;
    }
  }

  private onSource(ev: Event): void {
    this.source = (ev.target as HTMLSelectElement).value;
    this.label = "";
    void this.loadList();
  }

  private onLabel(ev: Event): void {
    this.label = (ev.target as HTMLSelectElement).value;
    void this.loadList();
  }

  private onQuery(ev: Event): void {
    this.query = (ev.target as HTMLInputElement).value;
    clearTimeout(this.searchTimer);
    this.searchTimer = setTimeout(() => void this.loadList(), SEARCH_DELAY_MS);
  }

  /** Labels to offer: the account's own, or those on the friend's recipes. */
  private get labelOptions(): string[] {
    if (this.source === MINE) return this.sources?.labels ?? [];
    const labels = new Set<string>();
    for (const recipe of this.list?.recipes ?? []) recipe.labels.forEach((l) => labels.add(l));
    if (this.label) labels.add(this.label);
    return [...labels].sort((a, b) => a.localeCompare(b));
  }

  protected render() {
    if (this.recipe) return this.renderRecipe(this.recipe);
    return html`
      <div class="filters">
        ${this.sources && this.sources.friends.length
          ? html`<select aria-label="Whose recipes" @change=${this.onSource}>
              <option value=${MINE} ?selected=${this.source === MINE}>My recipes</option>
              ${this.sources.friends.map(
                (f) => html`<option value=${f.id} ?selected=${this.source === f.id}>${f.name}</option>`,
              )}
            </select>`
          : nothing}
        <select aria-label="Label" @change=${this.onLabel}>
          <option value="" ?selected=${!this.label}>All labels</option>
          ${this.labelOptions.map((l) => html`<option value=${l} ?selected=${this.label === l}>${l}</option>`)}
        </select>
        <input type="search" placeholder="Search titles" aria-label="Search titles" .value=${this.query} @input=${this.onQuery} />
      </div>
      ${this.error ? html`<p class="error">${this.error}</p>` : nothing}
      ${this.renderList()}
    `;
  }

  private renderList() {
    if (!this.list) return html`<p class="muted">Loading…</p>`;
    if (this.list.recipes.length === 0) return html`<p class="muted">No recipes match.</p>`;
    const more = this.list.total - this.list.recipes.length;
    return html`
      <ul class="recipes">
        ${this.list.recipes.map(
          (r) => html`
            <li>
              <button @click=${() => void this.open(r.id)}>
                <span class="title">${r.title}</span>
                ${r.labels.length ? html`<span class="labels">${r.labels.join(" · ")}</span>` : nothing}
              </button>
            </li>
          `,
        )}
      </ul>
      ${more > 0 ? html`<p class="muted">${more} more. Search or pick a label to narrow the list.</p>` : nothing}
    `;
  }

  private renderRecipe(r: Recipe) {
    const facts = [
      r.servings && `Serves: ${r.servings}`,
      r.active_time && `Active: ${r.active_time}`,
      r.total_time && `Total: ${r.total_time}`,
    ].filter(Boolean);
    return html`
      <button class="back" @click=${() => (this.recipe = undefined)}>← All recipes</button>
      <h2>${r.title}</h2>
      ${r.owner_name && this.source !== MINE ? html`<p class="muted">From ${r.owner_name}</p>` : nothing}
      ${r.description ? html`<p>${r.description}</p>` : nothing}
      ${facts.length ? html`<p class="facts">${facts.join(" · ")}</p>` : nothing}
      ${r.labels.length ? html`<p class="labels">${r.labels.join(" · ")}</p>` : nothing}
      ${r.ingredients.length
        ? html`<h3>Ingredients</h3>
            <ul class="ingredients">
              ${r.ingredients.map((line) => {
                const header = sectionHeader(line);
                return header ? html`<li class="section">${header}</li>` : html`<li>${line}</li>`;
              })}
            </ul>`
        : nothing}
      ${r.instructions.length ? html`<h3>Directions</h3>${this.renderSteps(r.instructions)}` : nothing}
      ${r.notes ? html`<h3>Notes</h3><p class="notes">${r.notes}</p>` : nothing}
      ${r.source || r.source_url ? html`<p class="muted">Source: ${r.source || r.source_url}</p>` : nothing}
    `;
  }

  /** Numbered steps; a `[Header]` line starts a new section and restarts the numbering. */
  private renderSteps(lines: string[]) {
    const groups: { header?: string; steps: string[] }[] = [{ steps: [] }];
    for (const line of lines) {
      const header = sectionHeader(line);
      if (header) groups.push({ header, steps: [] });
      else groups[groups.length - 1].steps.push(line);
    }
    return groups
      .filter((g) => g.header || g.steps.length)
      .map(
        (g) => html`
          ${g.header ? html`<h4>${g.header}</h4>` : nothing}
          <ol class="steps">
            ${g.steps.map((step) => html`<li>${step}</li>`)}
          </ol>
        `,
      );
  }

  static styles = css`
    :host {
      display: block;
    }
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 8px;
    }
    select,
    input {
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, var(--ha-card-background));
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 6px 8px;
      min-width: 0;
    }
    input {
      flex: 1 1 140px;
    }
    ul.recipes {
      list-style: none;
      margin: 0;
      padding: 0;
      max-height: 420px;
      overflow-y: auto;
    }
    ul.recipes button {
      all: unset;
      box-sizing: border-box;
      display: flex;
      flex-direction: column;
      width: 100%;
      padding: 8px 4px;
      cursor: pointer;
      border-bottom: 1px solid var(--divider-color);
    }
    ul.recipes button:hover,
    ul.recipes button:focus-visible {
      background: var(--secondary-background-color);
    }
    .labels,
    .muted,
    .facts {
      color: var(--secondary-text-color);
      font-size: 0.9em;
    }
    .back {
      all: unset;
      cursor: pointer;
      color: var(--primary-color);
    }
    h2 {
      margin: 8px 0 4px;
      font-size: 1.3em;
    }
    h3 {
      margin: 16px 0 4px;
      font-size: 1.05em;
    }
    h4 {
      margin: 8px 0 2px;
    }
    li.section {
      list-style: none;
      font-weight: 500;
      margin: 8px 0 2px -1em;
    }
    .steps li {
      margin-bottom: 6px;
    }
    .notes {
      white-space: pre-line;
    }
    .error {
      color: var(--error-color);
    }
  `;
}

function errorText(err: unknown, fallback: string): string {
  const message = (err as { message?: string } | undefined)?.message;
  return message ? `${fallback} (${message})` : fallback;
}
