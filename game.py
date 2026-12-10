"""Pure recipe and scoring rules for Café Rush."""

RECIPES = {
    "Espresso": ("espresso",),
    "Latte": ("espresso", "milk"),
    "Mocha": ("espresso", "milk", "chocolate"),
}
INGREDIENTS = ("espresso", "milk", "chocolate")
ORDERS_PER_ROUND = 5
POINTS_PER_DRINK = 20


def serve(order, ingredients):
    """Return the points for a valid selection, including an incorrect drink."""
    if order not in RECIPES or any(item not in INGREDIENTS for item in ingredients):
        raise ValueError("Choose ingredients from the menu.")
    if len(set(ingredients)) != len(ingredients):
        raise ValueError("Select each ingredient only once.")
    return POINTS_PER_DRINK if set(ingredients) == set(RECIPES[order]) else 0

