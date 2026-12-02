/** The parts of Home Assistant's frontend objects this card uses. */

export interface HomeAssistant {
  callWS<T>(msg: { type: string; [key: string]: unknown }): Promise<T>;
  connection?: {
    subscribeMessage<T>(callback: (msg: T) => void, msg: { type: string; [key: string]: unknown }): Promise<() => void>;
  };
  localize?: (key: string) => string;
  locale?: { language?: string; first_weekday?: string };
}

/** What a card shows. Chosen in the card editor, one per card (docs/decisions/0005). */
export type CardView = "overview" | "recipes" | "shopping_list" | "meal_plan";

export interface RecipeSageCardConfig {
  type: string;
  title?: string;
  view?: CardView;
  /** Config entry of the RecipeSage account; defaults to the only one. */
  entry_id?: string;
  /** Recipes view: "mine" or a friend's user ID. */
  source?: string;
  /** Recipes view: start filtered to this label. */
  label?: string;
  /** Shopping list view: which list (shared lists have the same ID in every account). */
  list_id?: string;
  /** Shopping list view: show checked items (default true). */
  show_checked?: boolean;
  /** Meal plan view: which plan (shared plans have the same ID in every account). */
  plan_id?: string;
  /** Meal plan view: how many days to show (default 7). */
  days?: number;
  /** Meal plan view: start at the beginning of the week (default) or today. */
  start?: "week" | "today";
}

/** One list from `recipesage/shopping/lists`. */
export interface ShoppingListRef {
  entry_id: string;
  account: string;
  list_id: string;
  title: string;
}

export interface ShoppingItem {
  id: string;
  title: string;
  completed: boolean;
  category: string | null;
  created_by: string | null;
  last_edited_by: string | null;
  updated_at: string;
}

/** What a write command returns: the change-history ID, for undo. */
export interface WriteResult {
  journal_id: string | null;
}

/** Returned by `recipesage/accounts`. */
export interface Account {
  entry_id: string;
  title: string;
  loaded: boolean;
}

/** Returned by `recipesage/recipes/sources`. */
export interface RecipeSources {
  entry_id: string;
  labels: string[];
  friends: { id: string; name: string }[];
}

/** One item of `recipesage/recipes/list`. */
export interface RecipeSummary {
  id: string;
  title: string;
  owner_id: string;
  owner_name: string | null;
  labels: string[];
  rating: number | null;
}

export interface RecipeList {
  total: number;
  recipes: RecipeSummary[];
}

/** Returned by `recipesage/recipes/get`. */
export interface Recipe extends RecipeSummary {
  description: string;
  servings: string;
  active_time: string;
  total_time: string;
  source: string;
  source_url: string;
  ingredients: string[];
  instructions: string[];
  notes: string;
}

/** One plan from `recipesage/meal_plan/plans`. */
export interface MealPlanRef {
  entry_id: string;
  account: string;
  plan_id: string;
  title: string;
  meals: { value: string; label: string }[];
}

export interface MealItem {
  id: string;
  title: string;
  /** YYYY-MM-DD */
  date: string;
  meal: string;
  recipe_id: string | null;
  recipe_title: string | null;
  notes: string;
  created_by: string | null;
  last_edited_by: string | null;
  updated_at: string;
}

/** What `recipesage/meal_plan/subscribe` pushes. `window` is the range of dates the integration mirrors. */
export interface MealPlanPush {
  items: MealItem[];
  window: { start: string; end: string };
}
