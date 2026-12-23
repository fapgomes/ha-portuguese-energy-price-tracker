"""Checks on the config flow source, which needs Home Assistant to be imported."""

import ast
from pathlib import Path

SOURCE = (
    Path(__file__).parents[1]
    / "custom_components"
    / "portuguese_energy_price_tracker"
    / "config_flow.py"
)


def test_number_selector_steps_are_accepted_by_home_assistant():
    """Home Assistant rejects a step below 0.001, which breaks the whole form."""
    steps = [
        ast.literal_eval(keyword.value)
        for node in ast.walk(ast.parse(SOURCE.read_text(encoding="utf-8")))
        if isinstance(node, ast.Call)
        and getattr(node.func, "attr", None) == "NumberSelectorConfig"
        for keyword in node.keywords
        if keyword.arg == "step"
    ]

    assert steps
    assert all(step == "any" or step >= 0.001 for step in steps)
