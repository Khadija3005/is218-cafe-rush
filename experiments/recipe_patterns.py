"""Compare the AI-suggested recipe lookup against the conditional baseline."""
from game import INGREDIENTS, serve
from test_app import EXPECTED, SELECTIONS


def conditional(order, ingredients):
    if order not in ("Espresso", "Latte", "Mocha") or any(
        item not in INGREDIENTS for item in ingredients
    ):
        raise ValueError("Choose ingredients from the menu.")
    chosen = set(ingredients)
    if len(chosen) != len(ingredients):
        raise ValueError("Select each ingredient only once.")
    if order == "Espresso":
        correct = chosen == {"espresso"}
    elif order == "Latte":
        correct = chosen == {"espresso", "milk"}
    else:
        correct = chosen == {"espresso", "milk", "chocolate"}
    return 20 if correct else 0


for rule in (conditional, serve):
    for order, scores in EXPECTED.items():
        for index, ingredients in enumerate(SELECTIONS):
            assert rule(order, ingredients) == scores[index]
            assert rule(order, ingredients[::-1]) == scores[index]
    for order, ingredients in (("Water", ()), ("Latte", ("ice",)), ("Latte", ("milk", "milk"))):
        try:
            rule(order, ingredients)
        except ValueError:
            pass
        else:
            raise AssertionError((rule.__name__, order, ingredients))
    print(f"{rule.__name__}: 48 scoring checks and 3 validation checks passed")

