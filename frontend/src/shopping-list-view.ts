/**
 * Shopping list view: check off, rename, remove and add items, with undo.
 * Every change goes through the integration's write gateway as the viewing
 * HA user, so permissions, conflict checks and the change history apply.
 */
import { LitElement, css, html, nothing } from "lit";
import { property, state } from "lit/decorators.js";

import type { HomeAssistant, RecipeSageCardConfig, ShoppingItem, ShoppingListRef, WriteResult } from "./types";

const UNDO_SECONDS = 8;
const NO_CATEGORY = "Other";

/** Group items by category, categories sorted, uncategorised last; item order kept. */
export function groupByCategory(items: ShoppingItem[]): [string, ShoppingItem[]][] {
  const groups = new Map<string, ShoppingItem[]>();
  for (const item of items) {
    const key = item.category ?? "";
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }
  return [...groups.entries()]
    .sort(([a], [b]) => (a === "" ? 1 : b === "" ? -1 : a.localeCompare(b)))
    .map(([key, list]) => [key || NO_CATEGORY, list]);
}

export class RecipeSageShoppingListView extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @property({ attribute: false }) config?: RecipeSageCardConfig;

  @state() private items?: ShoppingItem[];
  @state() private accounts: ShoppingListRef[] = [];
  @state() private actingAs?: string;
  @state() private error?: string;
  @state() private editing?: string;
  @state() private toast?: { text: string; journalId: string | null; entryId: string };

  private unsubscribe?: () => void;
  private toastTimer?: ReturnType<typeof setTimeout>;
  private started = false;

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this.unsubscribe?.();
    this.unsubscribe = undefined;
    this.started = false;
    clearTimeout(this.toastTimer);
  }

  protected updated(changed: Map<string, unknown>): void {
    if ((changed.has("hass") || changed.has("config")) && this.hass && this.config && !this.started) {
      this.started = true;
      void this.start();
    }
  }

  private get listRef(): ShoppingListRef | undefined {
    return this.accounts.find((a) => a.entry_id === this.actingAs) ?? this.accounts[0];
  }

  async start(): Promise<void> {
    const hass = this.hass!;
    const config = this.config!;
    try {
      const lists = await hass.callWS<ShoppingListRef[]>({ type: "recipesage/shopping/lists" });
      const listId = config.list_id ?? lists[0]?.list_id;
      // A list shared between accounts appears once per account: those are who you can act as.
      this.accounts = lists.filter((l) => l.list_id === listId);
      const home = this.accounts.find((a) => a.entry_id === config.entry_id) ?? this.accounts[0];
      if (!home) {
        this.error = "That shopping list isn't available. Check the card's settings.";
        return;
      }
      this.actingAs = home.entry_id;
      if (!hass.connection) return;
      this.unsubscribe = await hass.connection.subscribeMessage<{ items: ShoppingItem[] }>(
        (msg) => {
          this.items = msg.items;
        },
        { type: "recipesage/shopping/subscribe", entry_id: home.entry_id, list_id: home.list_id },
      );
    } catch (err) {
      this.error = errorText(err, "Could not load the shopping list.");
    }
  }

  private async write(type: string, data: Record<string, unknown>, describe: string): Promise<void> {
    const ref = this.listRef;
    if (!this.hass || !ref) return;
    try {
      const result = await this.hass.callWS<WriteResult>({
        type: `recipesage/shopping/${type}`,
        entry_id: ref.entry_id,
        list_id: ref.list_id,
        ...data,
      });
      this.error = undefined;
      this.showToast(describe, result.journal_id, ref.entry_id);
    } catch (err) {
      this.error = errorText(err, "That change wasn't made.");
    }
  }

  private showToast(text: string, journalId: string | null, entryId: string): void {
    clearTimeout(this.toastTimer);
    this.toast = { text, journalId, entryId };
    this.toastTimer = setTimeout(() => (this.toast = undefined), UNDO_SECONDS * 1000);
  }

  private async undo(): Promise<void> {
    const toast = this.toast;
    if (!this.hass || !toast?.journalId) return;
    this.toast = undefined;
    try {
      await this.hass.callWS({ type: "recipesage/undo", entry_id: toast.entryId, journal_id: toast.journalId });
      this.error = undefined;
    } catch (err) {
      this.error = errorText(err, "Couldn't undo that.");
    }
  }

  toggle(item: ShoppingItem): Promise<void> {
    return this.write(
      "update",
      { item_id: item.id, updated_at: item.updated_at, completed: !item.completed },
      `${item.completed ? "Unchecked" : "Checked"} ${item.title}`,
    );
  }

  rename(item: ShoppingItem, title: string): Promise<void> {
    // Enter saves and closes the box, and closing it fires blur, which would save
    // a second time with the item's old version (and be refused as a conflict).
    if (this.editing !== item.id) return Promise.resolve();
    this.editing = undefined;
    title = title.trim();
    if (!title || title === item.title) return Promise.resolve();
    return this.write("update", { item_id: item.id, updated_at: item.updated_at, title }, `Renamed to ${title}`);
  }

  removeItems(items: ShoppingItem[]): Promise<void> {
    const describe = items.length === 1 ? `Removed ${items[0].title}` : `Removed ${items.length} items`;
    return this.write("delete", { items: Object.fromEntries(items.map((i) => [i.id, i.updated_at])) }, describe);
  }

  add(title: string): Promise<void> {
    title = title.trim();
    if (!title) return Promise.resolve();
    return this.write("add", { title }, `Added ${title}`);
  }

  private onAdd(ev: Event): void {
    ev.preventDefault();
    const input = (ev.target as HTMLFormElement).querySelector("input") as HTMLInputElement;
    void this.add(input.value);
    input.value = "";
  }

  protected render() {
    const open = this.items?.filter((i) => !i.completed) ?? [];
    const done = this.items?.filter((i) => i.completed) ?? [];
    const showChecked = this.config?.show_checked ?? true;
    return html`
      ${this.accounts.length > 1
        ? html`<label class="acting"
            >Acting as
            <select @change=${(e: Event) => (this.actingAs = (e.target as HTMLSelectElement).value)}>
              ${this.accounts.map(
                (a) => html`<option value=${a.entry_id} ?selected=${a.entry_id === this.actingAs}>${a.account}</option>`,
              )}
            </select></label
          >`
        : nothing}
      <form class="add" @submit=${this.onAdd}>
        <input type="text" placeholder="Add an item" aria-label="Add an item" maxlength="254" />
        <button type="submit">Add</button>
      </form>
      ${this.error ? html`<p class="error">${this.error}</p>` : nothing}
      ${this.items === undefined
        ? this.error
          ? nothing
          : html`<p class="muted">Loading…</p>`
        : html`
            ${open.length === 0 ? html`<p class="muted">Nothing to buy.</p>` : nothing}
            ${groupByCategory(open).map(
              ([category, items]) => html`<h4>${category}</h4>
                <ul>
                  ${items.map((i) => this.renderItem(i))}
                </ul>`,
            )}
            ${showChecked && done.length
              ? html`<div class="done-header">
                    <h4>Checked (${done.length})</h4>
                    <button class="link" @click=${() => void this.removeItems(done)}>Remove checked</button>
                  </div>
                  <ul class="done">
                    ${done.map((i) => this.renderItem(i))}
                  </ul>`
              : nothing}
          `}
      ${this.toast
        ? html`<div class="toast" role="status">
            <span>${this.toast.text}</span>
            ${this.toast.journalId ? html`<button class="link" @click=${() => void this.undo()}>Undo</button>` : nothing}
          </div>`
        : nothing}
    `;
  }

  private renderItem(item: ShoppingItem) {
    const meta = [item.created_by && `added by ${item.created_by}`, item.last_edited_by && `changed by ${item.last_edited_by}`]
      .filter(Boolean)
      .join(" · ");
    return html`
      <li data-id=${item.id}>
        <input
          type="checkbox"
          .checked=${item.completed}
          aria-label=${item.completed ? `Uncheck ${item.title}` : `Check ${item.title}`}
          @change=${() => void this.toggle(item)}
        />
        ${this.editing === item.id
          ? html`<input
              class="rename"
              .value=${item.title}
              aria-label="New name"
              @keydown=${(e: KeyboardEvent) => {
                if (e.key === "Enter") void this.rename(item, (e.target as HTMLInputElement).value);
                if (e.key === "Escape") this.editing = undefined;
              }}
              @blur=${(e: Event) => void this.rename(item, (e.target as HTMLInputElement).value)}
            />`
          : html`<span class="title" @dblclick=${() => (this.editing = item.id)}>
              ${item.title}${meta ? html`<small>${meta}</small>` : nothing}
            </span>`}
        <button class="icon" aria-label="Rename ${item.title}" @click=${() => (this.editing = item.id)}>✎</button>
        <button class="icon" aria-label="Remove ${item.title}" @click=${() => void this.removeItems([item])}>×</button>
      </li>
    `;
  }

  static styles = css`
    :host {
      display: block;
    }
    form.add {
      display: flex;
      gap: 8px;
      margin-bottom: 8px;
    }
    input[type="text"],
    input.rename,
    select {
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, var(--ha-card-background));
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 6px 8px;
      min-width: 0;
    }
    form.add input {
      flex: 1;
    }
    button {
      font: inherit;
      cursor: pointer;
      color: var(--primary-color);
      background: none;
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 4px 10px;
    }
    button.icon,
    button.link {
      border: none;
      padding: 2px 6px;
    }
    button.icon {
      color: var(--secondary-text-color);
    }
    .acting {
      display: block;
      margin-bottom: 8px;
      color: var(--secondary-text-color);
    }
    h4 {
      margin: 12px 0 4px;
      color: var(--secondary-text-color);
      font-weight: 500;
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    li {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 4px 0;
      border-bottom: 1px solid var(--divider-color);
    }
    li .title {
      flex: 1;
      display: flex;
      flex-direction: column;
    }
    li input.rename {
      flex: 1;
    }
    small {
      color: var(--secondary-text-color);
      font-size: 0.8em;
    }
    ul.done .title {
      text-decoration: line-through;
      color: var(--secondary-text-color);
    }
    .done-header {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
    }
    .toast {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: 8px;
      padding: 6px 10px;
      border-radius: 6px;
      background: var(--secondary-background-color);
    }
    .muted {
      color: var(--secondary-text-color);
    }
    .error {
      color: var(--error-color);
    }
  `;
}

function errorText(err: unknown, fallback: string): string {
  const message = (err as { message?: string } | undefined)?.message;
  return message ? `${fallback} ${message}` : fallback;
}
