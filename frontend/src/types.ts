/** The parts of Home Assistant's frontend objects this card uses. */

export interface HomeAssistant {
  callWS<T>(msg: { type: string; [key: string]: unknown }): Promise<T>;
  localize?: (key: string) => string;
}

/** What a card shows. Chosen in the card editor, one per card (docs/decisions/0005). */
export type CardView = "overview" | "recipes";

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
