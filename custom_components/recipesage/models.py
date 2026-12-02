"""Typed views of RecipeSage API responses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def split_lines(value: Any) -> list[str]:
    """RecipeSage stores ingredients and instructions as newline-separated text.

    Blank lines are dropped. Section headers, which RecipeSage writes as
    `[Header]`, are kept as their own lines.
    """
    return [line.strip() for line in _text(value).splitlines() if line.strip()]


def _labels(raw: Any) -> tuple[str, ...]:
    titles = {
        item["label"]["title"]
        for item in raw or []
        if isinstance(item, dict) and isinstance(item.get("label"), dict) and item["label"].get("title")
    }
    return tuple(sorted(titles, key=str.casefold))


def _owner_name(raw: dict[str, Any]) -> str | None:
    user = raw.get("user")
    if isinstance(user, dict):
        return user.get("name") or user.get("handle") or None
    return None


@dataclass(frozen=True, slots=True)
class RecipeSummary:
    """A recipe as it appears in lists."""

    id: str
    title: str
    owner_id: str
    owner_name: str | None
    labels: tuple[str, ...]
    rating: int | None
    updated_at: str | None

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> RecipeSummary:
        return cls(
            id=raw["id"],
            title=_text(raw.get("title")) or "Untitled",
            owner_id=raw.get("userId", ""),
            owner_name=_owner_name(raw),
            labels=_labels(raw.get("recipeLabels")),
            rating=raw.get("rating"),
            updated_at=raw.get("updatedAt"),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "owner_id": self.owner_id,
            "owner_name": self.owner_name,
            "labels": list(self.labels),
            "rating": self.rating,
        }


@dataclass(frozen=True, slots=True)
class Recipe:
    """A full recipe: what `get_recipe` returns."""

    id: str
    title: str
    description: str
    servings: str
    active_time: str
    total_time: str
    source: str
    source_url: str
    ingredients: list[str]
    instructions: list[str]
    notes: str
    labels: tuple[str, ...]
    owner_id: str
    owner_name: str | None
    rating: int | None
    updated_at: str | None

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> Recipe:
        return cls(
            id=raw["id"],
            title=_text(raw.get("title")) or "Untitled",
            description=_text(raw.get("description")),
            servings=_text(raw.get("yield")),
            active_time=_text(raw.get("activeTime")),
            total_time=_text(raw.get("totalTime")),
            source=_text(raw.get("source")),
            source_url=_text(raw.get("url")),
            ingredients=split_lines(raw.get("ingredients")),
            instructions=split_lines(raw.get("instructions")),
            notes=_text(raw.get("notes")),
            labels=_labels(raw.get("recipeLabels")),
            owner_id=raw.get("userId", ""),
            owner_name=_owner_name(raw),
            rating=raw.get("rating"),
            updated_at=raw.get("updatedAt"),
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "servings": self.servings,
            "active_time": self.active_time,
            "total_time": self.total_time,
            "source": self.source,
            "source_url": self.source_url,
            "ingredients": self.ingredients,
            "instructions": self.instructions,
            "notes": self.notes,
            "labels": list(self.labels),
            "owner_id": self.owner_id,
            "owner_name": self.owner_name,
            "rating": self.rating,
        }


@dataclass(frozen=True, slots=True)
class Friend:
    """A RecipeSage friend of the account."""

    id: str
    name: str

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> Friend:
        return cls(id=raw["id"], name=_text(raw.get("name")) or _text(raw.get("handle")) or "Friend")


# Shopping lists and meal plans (phase 3 client; HA surfaces in phases 4 and 5)


def _creator(raw: dict[str, Any]) -> str | None:
    """RecipeSage records who created an item, not who last edited it."""
    return _owner_name(raw)


@dataclass(frozen=True, slots=True)
class ShoppingList:
    id: str
    title: str
    owner_name: str | None

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> ShoppingList:
        return cls(id=raw["id"], title=_text(raw.get("title")) or "Shopping list", owner_name=_owner_name(raw))


@dataclass(frozen=True, slots=True)
class ShoppingListItem:
    id: str
    title: str
    completed: bool
    category: str | None
    recipe_id: str | None
    created_by: str | None
    updated_at: str

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> ShoppingListItem:
        return cls(
            id=raw["id"],
            title=raw["title"],
            completed=bool(raw["completed"]),
            category=raw.get("categoryTitle") or None,
            recipe_id=raw.get("recipeId"),
            created_by=_creator(raw),
            updated_at=raw["updatedAt"],
        )

    def fields(self) -> dict[str, Any]:
        """The editable fields, in the integration's own names."""
        return {
            "title": self.title,
            "completed": self.completed,
            "category": self.category,
            "recipe_id": self.recipe_id,
        }


@dataclass(frozen=True, slots=True)
class MealPlan:
    id: str
    title: str
    owner_name: str | None
    meal_options: tuple[str, ...]

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> MealPlan:
        return cls(
            id=raw["id"],
            title=_text(raw.get("title")) or "Meal plan",
            owner_name=_owner_name(raw),
            meal_options=meal_options(raw.get("customMealOptions")),
        )


DEFAULT_MEALS = ("breakfast", "lunch", "dinner", "snacks", "other")


def meal_options(custom: Any) -> tuple[str, ...]:
    """The meals a plan offers. Custom options are newline-separated, each optionally prefixed `#rrggbb `."""
    lines = [line.strip() for line in _text(custom).splitlines() if line.strip()]
    if not lines:
        return DEFAULT_MEALS
    return tuple(line.split(" ", 1)[1].strip() if line.startswith("#") and " " in line else line for line in lines)


@dataclass(frozen=True, slots=True)
class MealPlanItem:
    id: str
    title: str
    date: str  # YYYY-MM-DD
    meal: str
    recipe_id: str | None
    notes: str
    created_by: str | None
    updated_at: str
    recipe_title: str | None = None  # the linked recipe's title, for display only

    @classmethod
    def from_api(cls, raw: dict[str, Any]) -> MealPlanItem:
        recipe = raw.get("recipe")
        return cls(
            id=raw["id"],
            title=raw["title"],
            date=raw.get("scheduledDate") or (raw.get("scheduled") or "")[:10],
            meal=raw["meal"],
            recipe_id=raw.get("recipeId"),
            notes=raw.get("notes") or "",
            created_by=_creator(raw),
            updated_at=raw["updatedAt"],
            recipe_title=(_text(recipe.get("title")) or None) if isinstance(recipe, dict) else None,
        )

    def fields(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "date": self.date,
            "meal": self.meal,
            "recipe_id": self.recipe_id,
            "notes": self.notes,
        }
