/** The parts of Home Assistant's frontend objects this card uses. */

export interface HomeAssistant {
  callWS<T>(msg: { type: string; [key: string]: unknown }): Promise<T>;
  localize?: (key: string) => string;
}

export interface RecipeSageCardConfig {
  type: string;
  title?: string;
}

/** Returned by the `recipesage/accounts` websocket command. */
export interface Account {
  entry_id: string;
  title: string;
  loaded: boolean;
}
