/**
 * Meal plan view: a week (or any number of days) of a meal plan. Add recipes
 * or dishes, move items to another day or meal (drag, or edit), reorder
 * within a meal, rename, add notes and remove, with undo. Every change goes
 * through the integration's write gateway as the viewing HA user, so
 * permissions, conflict checks and the change history apply. The order
 * within a meal is kept in Home Assistant only.
 */
import { LitElement, css, html, nothing } from "lit";
import { property, state } from "lit/decorators.js";

import type {
  HomeAssistant,
  MealItem,
  MealPlanPush,
  MealPlanRef,
  RecipeList,
  RecipeSageCardConfig,
  RecipeSummary,
  WriteResult,
} from "./types";

const UNDO_SECONDS = 8;
const WEEKDAYS = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"];
const MAX_SUGGESTIONS = 20;

// Dates are local calendar days, as YYYY-MM-DD strings (what RecipeSage uses).

export function isoDate(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function parse(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

export function addDays(iso: string, days: number): string {
  const d = parse(iso);
  d.setDate(d.getDate() + days);
  return isoDate(d);
}

/** The first day of the week containing `iso`. `firstWeekday` is 0 (Sunday) to 6. */
export function startOfWeek(iso: string, firstWeekday: number): string {
  const back = (parse(iso).getDay() - firstWeekday + 7) % 7;
  return addDays(iso, -back);
}

/** Home Assistant's first-weekday setting as 0–6; Monday unless a specific day is set. */
export function firstWeekday(hass?: HomeAssistant): number {
  const index = WEEKDAYS.indexOf(hass?.locale?.first_weekday ?? "");
  return index === -1 ? 1 : index;
}

/** Items grouped by day and then by meal, in the plan's meal order (unknown meals last). Days without items are kept. */
export function groupByDay(
  items: MealItem[],
  days: string[],
  meals: { value: string; label: string }[],
): { date: string; meals: { meal: string; label: string; items: MealItem[] }[] }[] {
  const order = meals.map((m) => m.value.toLowerCase());
  const label = (meal: string) => meals.find((m) => m.value.toLowerCase() === meal.toLowerCase())?.label ?? meal;
  return days.map((date) => {
    const groups = new Map<string, MealItem[]>();
    for (const item of items.filter((i) => i.date === date)) {
      const key = item.meal.toLowerCase();
      groups.set(key, [...(groups.get(key) ?? []), item]);
    }
    const rank = (key: string) => (order.includes(key) ? order.indexOf(key) : order.length);
    return {
      date,
      meals: [...groups.entries()]
        .sort(([a], [b]) => rank(a) - rank(b) || a.localeCompare(b))
        .map(([, list]) => ({ meal: list[0].meal, label: label(list[0].meal), items: list })),
    };
  });
}

interface Toast {
  text: string;
  journalId: string | null;
  entryId: string;
}

export class RecipeSageMealPlanView extends LitElement {
  @property({ attribute: false }) hass?: HomeAssistant;
  @property({ attribute: false }) config?: RecipeSageCardConfig;

  @state() private items?: MealItem[];
  @state() private window?: { start: string; end: string };
  @state() private accounts: MealPlanRef[] = [];
  @state() private actingAs?: string;
  @state() private from?: string;
  @state() private error?: string;
  @state() private editing?: string;
  @state() private adding?: string;
  @state() private suggestions: RecipeSummary[] = [];
  @state() private toast?: Toast;

  private unsubscribe?: () => void;
  private toastTimer?: ReturnType<typeof setTimeout>;
  private searchTimer?: ReturnType<typeof setTimeout>;
  private dragged?: MealItem;
  private started = false;

  disconnectedCallback(): void {
    super.disconnectedCallback();
    this.unsubscribe?.();
    this.unsubscribe = undefined;
    this.started = false;
    clearTimeout(this.toastTimer);
    clearTimeout(this.searchTimer);
  }

  protected updated(changed: Map<string, unknown>): void {
    if (changed.has("adding") && this.adding) {
      // The form opens at the top of the day; put the cursor in it so it can't be missed.
      const input = this.shadowRoot?.querySelector<HTMLInputElement>("form.add input");
      input?.focus();
      input?.scrollIntoView?.({ block: "nearest" });
    }
    if ((changed.has("hass") || changed.has("config")) && this.hass && this.config && !this.started) {
      this.started = true;
      void this.start();
    }
  }

  private get plan(): MealPlanRef | undefined {
    return this.accounts.find((a) => a.entry_id === this.actingAs) ?? this.accounts[0];
  }

  private get dayCount(): number {
    return Math.min(31, Math.max(1, Math.round(this.config?.days ?? 7)));
  }

  private get days(): string[] {
    return this.from ? Array.from({ length: this.dayCount }, (_, n) => addDays(this.from!, n)) : [];
  }

  /** Where the view starts when opened, and on "Today". */
  private home(): string {
    const today = isoDate(new Date());
    return this.config?.start === "today" ? today : startOfWeek(today, firstWeekday(this.hass));
  }

  async start(): Promise<void> {
    const config = this.config!;
    try {
      const plans = await this.hass!.callWS<MealPlanRef[]>({ type: "recipesage/meal_plan/plans" });
      const planId = config.plan_id ?? plans[0]?.plan_id;
      // A plan shared between accounts appears once per account: those are who you can act as.
      this.accounts = plans.filter((p) => p.plan_id === planId);
      const home = this.accounts.find((a) => a.entry_id === config.entry_id) ?? this.accounts[0];
      if (!home) {
        this.error = "That meal plan isn't available. Check the card's settings.";
        return;
      }
      this.actingAs = home.entry_id;
      await this.show(this.home());
    } catch (err) {
      this.error = errorText(err, "Could not load the meal plan.");
    }
  }

  /** Show the days from `from`, and follow their changes. */
  async show(from: string): Promise<void> {
    const plan = this.plan;
    if (!this.hass?.connection || !plan) return;
    this.unsubscribe?.();
    this.unsubscribe = undefined;
    this.from = from;
    this.items = undefined;
    try {
      this.unsubscribe = await this.hass.connection.subscribeMessage<MealPlanPush>(
        (msg) => {
          this.items = msg.items;
          this.window = msg.window;
        },
        {
          type: "recipesage/meal_plan/subscribe",
          entry_id: plan.entry_id,
          plan_id: plan.plan_id,
          start: from,
          end: addDays(from, this.dayCount - 1),
        },
      );
    } catch (err) {
      this.error = errorText(err, "Could not load the meal plan.");
    }
  }

  private canGo(step: number): boolean {
    if (!this.from || !this.window) return true;
    const from = addDays(this.from, step);
    return from <= this.window.end && addDays(from, this.dayCount - 1) >= this.window.start;
  }

  private go(step: number): void {
    if (this.from && this.canGo(step)) void this.show(addDays(this.from, step));
  }

  // Changes

  private async write(type: string, data: Record<string, unknown>, describe: string): Promise<boolean> {
    const plan = this.plan;
    if (!this.hass || !plan) return false;
    try {
      const result = await this.hass.callWS<WriteResult>({
        type: `recipesage/meal_plan/${type}`,
        entry_id: plan.entry_id,
        plan_id: plan.plan_id,
        ...data,
      });
      this.error = undefined;
      if (describe) this.showToast(describe, result.journal_id, plan.entry_id);
      return true;
    } catch (err) {
      this.error = errorText(err, "That change wasn't made.");
      return false;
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

  add(date: string, meal: string, title: string, notes = ""): Promise<boolean> {
    title = title.trim();
    if (!title) return Promise.resolve(false);
    const recipe = this.suggestions.find((r) => r.title.toLowerCase() === title.toLowerCase());
    return this.write(
      "add",
      { date, meal, title, recipe_id: recipe?.id ?? null, ...(notes.trim() ? { notes: notes.trim() } : {}) },
      `Added ${title}`,
    );
  }

  /** Change some of an item's fields; unchanged ones aren't sent. */
  updateItem(item: MealItem, changes: Partial<Pick<MealItem, "date" | "meal" | "title" | "notes">>): Promise<boolean> {
    const same = (key: string, value: string) =>
      // Items can spell a meal differently from the plan ("dinner" vs "Dinner"); that isn't a move.
      key === "meal" ? value.toLowerCase() === item.meal.toLowerCase() : value === item[key as keyof MealItem];
    const changed = Object.fromEntries(
      Object.entries(changes).filter(([key, value]) => value !== undefined && !same(key, value)),
    );
    if (Object.keys(changed).length === 0) return Promise.resolve(true);
    const moved = "date" in changed || "meal" in changed;
    return this.write(
      "update",
      { item_id: item.id, updated_at: item.updated_at, ...changed },
      moved ? `Moved ${item.title}` : `Changed ${item.title}`,
    );
  }

  removeItem(item: MealItem): Promise<boolean> {
    return this.write("delete", { items: { [item.id]: item.updated_at } }, `Removed ${item.title}`);
  }

  /** Put `item` at `index` within its day and meal (HA-only order). */
  reorder(item: MealItem, index: number): Promise<boolean> {
    const slot = (this.items ?? []).filter(
      (i) => i.date === item.date && i.meal.toLowerCase() === item.meal.toLowerCase() && i.id !== item.id,
    );
    slot.splice(Math.max(0, Math.min(index, slot.length)), 0, item);
    return this.write("reorder", { date: item.date, meal: item.meal, item_ids: slot.map((i) => i.id) }, "");
  }

  /** Dropped `item` onto a day and meal, before `target` if dropped on an item. */
  drop(item: MealItem, date: string, meal: string, target?: MealItem): Promise<boolean> {
    if (item.date === date && item.meal.toLowerCase() === meal.toLowerCase()) {
      if (!target || target.id === item.id) return Promise.resolve(true);
      const slot = (this.items ?? []).filter((i) => i.date === date && i.meal.toLowerCase() === meal.toLowerCase());
      const without = slot.filter((i) => i.id !== item.id);
      return this.reorder(item, without.findIndex((i) => i.id === target.id));
    }
    return this.updateItem(item, { date, meal });
  }

  private searchRecipes(query: string): void {
    clearTimeout(this.searchTimer);
    const plan = this.plan;
    if (!this.hass || !plan || query.trim().length < 2) return;
    this.searchTimer = setTimeout(async () => {
      try {
        const result = await this.hass!.callWS<RecipeList>({
          type: "recipesage/recipes/list",
          entry_id: plan.entry_id,
          query: query.trim(),
        });
        this.suggestions = result.recipes.slice(0, MAX_SUGGESTIONS);
      } catch {
        this.suggestions = [];
      }
    }, 250);
  }

  private defaultMeal(): string {
    const meals = this.plan?.meals ?? [];
    return (meals.find((m) => m.value.toLowerCase() === "dinner") ?? meals[0])?.value ?? "dinner";
  }

  // Rendering

  protected render() {
    const plan = this.plan;
    const days = this.days;
    const today = isoDate(new Date());
    return html`
      <div class="nav">
        <button class="icon" aria-label="Earlier" ?disabled=${!this.canGo(-this.dayCount)} @click=${() => this.go(-this.dayCount)}>
          ‹
        </button>
        <button class="link" @click=${() => void this.show(this.home())}>Today</button>
        <button class="icon" aria-label="Later" ?disabled=${!this.canGo(this.dayCount)} @click=${() => this.go(this.dayCount)}>
          ›
        </button>
        <span class="range">${days.length ? `${dayLabel(days[0], false)} – ${dayLabel(days[days.length - 1], false)}` : ""}</span>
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
      </div>
      ${this.error ? html`<p class="error">${this.error}</p>` : nothing}
      ${this.items === undefined || !plan
        ? this.error
          ? nothing
          : html`<p class="muted">Loading…</p>`
        : html`<div class="days">
            ${groupByDay(this.items, days, plan.meals).map((d) => this.renderDay(d, d.date === today))}
          </div>`}
      ${this.toast
        ? html`<div class="toast" role="status">
            <span>${this.toast.text}</span>
            ${this.toast.journalId ? html`<button class="link" @click=${() => void this.undo()}>Undo</button>` : nothing}
          </div>`
        : nothing}
    `;
  }

  private renderDay(day: ReturnType<typeof groupByDay>[number], isToday: boolean) {
    return html`
      <section
        class="day ${isToday ? "today" : ""}"
        data-date=${day.date}
        @dragover=${(e: DragEvent) => this.dragged && e.preventDefault()}
        @drop=${(e: DragEvent) => this.onDrop(e, day.date)}
      >
        <header>
          <h4>${dayLabel(day.date, true)}</h4>
          <button class="icon" aria-label="Add to ${dayLabel(day.date, true)}" @click=${() => (this.adding = day.date)}>
            +
          </button>
        </header>
        ${this.adding === day.date ? this.renderAdd(day.date) : nothing}
        ${day.meals.map(
          (group) => html`
            <div
              class="meal"
              data-meal=${group.meal}
              @dragover=${(e: DragEvent) => this.dragged && e.preventDefault()}
              @drop=${(e: DragEvent) => this.onDrop(e, day.date, group.meal)}
            >
              <h5>${group.label}</h5>
              <ul>
                ${group.items.map((item, n) => this.renderItem(item, n, group.items.length))}
              </ul>
            </div>
          `,
        )}
      </section>
    `;
  }

  private renderItem(item: MealItem, index: number, count: number) {
    if (this.editing === item.id) return this.renderEdit(item);
    const meta = [
      item.recipe_title && item.recipe_title !== item.title ? item.recipe_title : "",
      item.notes,
      item.created_by && `added by ${item.created_by}`,
      item.last_edited_by && `changed by ${item.last_edited_by}`,
    ]
      .filter(Boolean)
      .join(" · ");
    return html`
      <li
        data-id=${item.id}
        draggable="true"
        @dragstart=${(e: DragEvent) => {
          this.dragged = item;
          e.dataTransfer?.setData("text/plain", item.title);
        }}
        @dragend=${() => (this.dragged = undefined)}
        @drop=${(e: DragEvent) => this.onDrop(e, item.date, item.meal, item)}
      >
        <span class="title" @dblclick=${() => (this.editing = item.id)}>
          ${item.title}${meta ? html`<small>${meta}</small>` : nothing}
        </span>
        ${count > 1
          ? html`<button class="icon" aria-label="Move ${item.title} up" ?disabled=${index === 0}
                @click=${() => void this.reorder(item, index - 1)}>↑</button>
              <button class="icon" aria-label="Move ${item.title} down" ?disabled=${index === count - 1}
                @click=${() => void this.reorder(item, index + 1)}>↓</button>`
          : nothing}
        <button class="icon" aria-label="Edit ${item.title}" @click=${() => (this.editing = item.id)}>✎</button>
        <button class="icon" aria-label="Remove ${item.title}" @click=${() => void this.removeItem(item)}>×</button>
      </li>
    `;
  }

  private renderMealSelect(selected: string) {
    const meals = this.plan?.meals ?? [];
    const known = meals.some((m) => m.value.toLowerCase() === selected.toLowerCase());
    return html`<select name="meal" aria-label="Meal">
      ${meals.map((m) => html`<option value=${m.value} ?selected=${m.value.toLowerCase() === selected.toLowerCase()}>${m.label}</option>`)}
      ${known ? nothing : html`<option value=${selected} selected>${selected}</option>`}
    </select>`;
  }

  private renderEdit(item: MealItem) {
    const save = async (e: Event) => {
      e.preventDefault();
      const form = new FormData(e.target as HTMLFormElement);
      const ok = await this.updateItem(item, {
        title: String(form.get("title") ?? "").trim() || item.title,
        date: String(form.get("date") ?? "") || item.date,
        meal: String(form.get("meal") ?? "") || item.meal,
        notes: String(form.get("notes") ?? ""),
      });
      if (ok) this.editing = undefined;
    };
    return html`
      <li class="edit">
        <form @submit=${save} @keydown=${(e: KeyboardEvent) => e.key === "Escape" && (this.editing = undefined)}>
          <input name="title" .value=${item.title} aria-label="Title" maxlength="254" required />
          <div class="row">
            <input name="date" type="date" .value=${item.date} aria-label="Date" required />
            ${this.renderMealSelect(item.meal)}
          </div>
          <textarea name="notes" .value=${item.notes} aria-label="Notes" placeholder="Notes" rows="2"></textarea>
          <div class="row">
            <button type="submit">Save</button>
            <button type="button" class="link" @click=${() => (this.editing = undefined)}>Cancel</button>
          </div>
        </form>
      </li>
    `;
  }

  private renderAdd(date: string) {
    const listId = `recipes-${date}`;
    const submit = async (e: Event) => {
      e.preventDefault();
      const form = new FormData(e.target as HTMLFormElement);
      const ok = await this.add(date, String(form.get("meal")), String(form.get("title") ?? ""));
      if (ok) {
        this.adding = undefined;
        this.suggestions = [];
      }
    };
    return html`
      <form class="add" @submit=${submit} @keydown=${(e: KeyboardEvent) => e.key === "Escape" && (this.adding = undefined)}>
        <input
          name="title"
          list=${listId}
          placeholder="Recipe or dish"
          aria-label="Recipe or dish"
          maxlength="254"
          autocomplete="off"
          required
          @input=${(e: Event) => this.searchRecipes((e.target as HTMLInputElement).value)}
        />
        <datalist id=${listId}>${this.suggestions.map((r) => html`<option value=${r.title}></option>`)}</datalist>
        <div class="row">
          ${this.renderMealSelect(this.defaultMeal())}
          <button type="submit">Add</button>
          <button type="button" class="link" @click=${() => (this.adding = undefined)}>Cancel</button>
        </div>
      </form>
    `;
  }

  private onDrop(e: DragEvent, date: string, meal?: string, target?: MealItem): void {
    const item = this.dragged;
    if (!item) return;
    e.preventDefault();
    e.stopPropagation();
    this.dragged = undefined;
    void this.drop(item, date, meal ?? item.meal, target);
  }

  static styles = css`
    :host {
      display: block;
    }
    .nav {
      display: flex;
      align-items: center;
      gap: 4px;
      flex-wrap: wrap;
      margin-bottom: 8px;
    }
    .range {
      color: var(--secondary-text-color);
      margin-left: 4px;
    }
    .acting {
      margin-left: auto;
      color: var(--secondary-text-color);
    }
    .days {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
      gap: 8px;
    }
    .day {
      border: 1px solid var(--divider-color);
      border-radius: 8px;
      padding: 6px 8px;
      min-height: 60px;
    }
    .day.today {
      border-color: var(--primary-color);
    }
    .day header {
      display: flex;
      justify-content: space-between;
      align-items: center;
    }
    h4 {
      margin: 0;
      font-weight: 500;
    }
    .today h4 {
      color: var(--primary-color);
    }
    h5 {
      margin: 6px 0 2px;
      font-weight: 500;
      font-size: 0.85em;
      color: var(--secondary-text-color);
    }
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }
    li {
      display: flex;
      align-items: center;
      gap: 2px;
      padding: 2px 0;
      cursor: grab;
    }
    li.edit {
      cursor: default;
    }
    li .title {
      flex: 1;
      display: flex;
      flex-direction: column;
      min-width: 0;
      overflow-wrap: anywhere;
    }
    small {
      color: var(--secondary-text-color);
      font-size: 0.8em;
      /* Long notes would stretch the day; the editor shows them in full. */
      display: -webkit-box;
      -webkit-box-orient: vertical;
      -webkit-line-clamp: 3;
      line-clamp: 3;
      overflow: hidden;
    }
    form {
      display: flex;
      flex-direction: column;
      gap: 4px;
      width: 100%;
      margin-top: 4px;
    }
    .row {
      display: flex;
      gap: 4px;
      flex-wrap: wrap;
    }
    input,
    select,
    textarea {
      font: inherit;
      color: var(--primary-text-color);
      background: var(--card-background-color, var(--ha-card-background));
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 4px 6px;
      min-width: 0;
    }
    button {
      font: inherit;
      cursor: pointer;
      color: var(--primary-color);
      background: none;
      border: 1px solid var(--divider-color);
      border-radius: 6px;
      padding: 2px 8px;
    }
    button.icon,
    button.link {
      border: none;
      padding: 2px 4px;
    }
    button.icon {
      color: var(--secondary-text-color);
    }
    button:disabled {
      opacity: 0.4;
      cursor: default;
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

/** "Mon 7 Dec" (with the weekday) or "7 Dec". */
function dayLabel(iso: string, weekday: boolean): string {
  return parse(iso).toLocaleDateString(undefined, {
    ...(weekday ? { weekday: "short" } : {}),
    day: "numeric",
    month: "short",
  });
}

function errorText(err: unknown, fallback: string): string {
  const message = (err as { message?: string } | undefined)?.message;
  return message ? `${fallback} ${message}` : fallback;
}
