"""The plan problem of the genetic algorithm, written as a 0/1 linear program.

The genetic algorithm chooses 1 option for each item and keeps the resources within their limits. The same problem is
a 0/1 linear program: one variable for each option of each item, exactly 1 chosen option for each item, and one
constraint for each resource. The linear program gives the exact optimum, so it measures how far the genetic algorithm
is from the best plan.
"""

# A variable name is pick|<item>|<option>. Item and option names hold no "|".
PREFIX = "pick"
SEPARATOR = "|"


def variable_name(item: str, option: str) -> str:
    return SEPARATOR.join((PREFIX, item, option))


def build_choice_program(items: list[dict], limits: list[dict]) -> dict:
    """Return the 0/1 linear program of the items and the limits, in the request format of the decisions service."""
    variables = []
    maximize = {}
    constraints = []
    for item in items:
        names = [variable_name(item["name"], option["name"]) for option in item["options"]]
        variables.extend(names)
        for name, option in zip(names, item["options"], strict=True):
            if option["value"]:
                maximize[name] = option["value"]
        constraints.append({"terms": dict.fromkeys(names, 1), "lower": 1, "upper": 1})
    for limit in limits:
        terms = {
            variable_name(item["name"], option["name"]): option["uses"][limit["resource"]]
            for item in items
            for option in item["options"]
            if option["uses"].get(limit["resource"])
        }
        constraint: dict = {"terms": terms}
        if limit.get("lower") is not None:
            constraint["lower"] = limit["lower"]
        if limit.get("upper") is not None:
            constraint["upper"] = limit["upper"]
        constraints.append(constraint)
    return {"variables": variables, "maximize": maximize, "constraints": constraints}


def read_choice_values(values: dict[str, int]) -> dict[str, str]:
    """Return the chosen option of each item from the values of the variables."""
    choices = {}
    for name, value in values.items():
        if value > 0.5:
            _, item, option = name.split(SEPARATOR, 2)
            choices[item] = option
    return choices
