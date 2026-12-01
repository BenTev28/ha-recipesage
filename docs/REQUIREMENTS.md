# Requirements for RecipeSage Home Assistant Custom Integration

## Goal
To create an integration that surfaces RecipeSage's meal planner, shopping list, and recipe book in Home Assistant dashboards, as well as allowing for automated triggers to and from RecipeSage changes

## Functions
The integration should have the following functions and features:

### Recipe List
The integration should allow for:
- Surface a user's recipe list(s) on a card
- Surface a user's shared friend list(s) on a card
- Use a user's recipe list(s) as picklist values
- Use a user's shared friend list(s) as picklist values
- Retrieve ingredient lists and directions from a recipe

The integration should **not** allow for:
- Adding a recipe
- Editing a recipe
- Deleting a recipe

### Shopping List
The integration should allow for:
- Surface a user's shopping list(s)
- Adding to a shopping list, manually or through automations
- Checking off items from a shopping list, manually or through automations
- Deleting items from a shopping list, manually or through automations
- Editing items from a shopping list, manually or through automations
- Triggering automations from any change to the shopping list

The integration should **not** allow for:
- Creating new shopping lists
- Deleting existing shopping lists

If the API has the capability the integration should:
- Show which user added or edited a shopping list item as metadata
- Allow for selecting who added or edited a shopping list item when using a shared dashboard

### Meal Planner
The integration should allow for:
- Surfacing a user's meal plan(s)
- Adding recipes to a user's meal plan(s), manually or through automations
- Removing recipes from a user's meal plan(s), manually or through automations
- Editing recipe order and timing on a user's meal plan(s), manually or through automations
- Triggering automations from any change to the meal plan(s)

The integration should **not** allow for:
- Deleting a meal plan
- Creating a meal plan

If the API has the capability the integration should:
- Show which user added or edited a meal plan item
- Allow for selecting who added or edited a meal plan item when using a shared dashboard

## Security
All security measures should be implemented at the API layer if possible.  If not, security measures can be implemented at the application layer.

The integration should allow for:
- Limiting permissions to add to or change any entity by user
- Undoing any change
- Writing all changes to an audit log in HA and/or RecipeSage
- Connecting to the RecipeSage API through secure credentials

## Guidelines and Rules
- Security and risk management should always be treated as the highest priority.  The integration must not open up any new risk surfaces to Home Assistant or RecipeSage's native functions and interfaces.  
- The preceding requirements are the base level 'must haves' for the integration.  Expanded functionality is possible and preferable as other use cases arise.
- The design of the integration should allow for users that install it to define their own HA and RecipeSage instances
- The design of the integration should support both self-hosted and cloud based RecipeSage instances
- The design of the integration should not limit itself to capabilities of the RecipeSage API.  If there are extensions of functionality that can be implemented at the application layer, but not on the API layer, those extensions should be supported with adequate documentation to let users know that they do not carry through to other RecipeSage interfaces.
