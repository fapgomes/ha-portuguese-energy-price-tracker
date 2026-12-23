"""Tests for the config flow texts."""
from __future__ import annotations

import json

import pytest

from conftest import PKG_DIR

NEW = {"energy_sensor", "cycle_start_day", "price_adjustment"}


def load(name: str) -> dict:
    return json.loads((PKG_DIR / name).read_text(encoding="utf-8"))


def keys(node: dict, prefix: str = "") -> set[str]:
    found = set()
    for key, value in node.items():
        found |= keys(value, f"{prefix}{key}.") if isinstance(value, dict) else {prefix + key}
    return found


@pytest.mark.parametrize("name", ["strings.json", "translations/en.json", "translations/pt.json"])
def test_new_options_have_texts(name):
    data = load(name)
    for step in (data["config"]["step"]["options"], data["options"]["step"]["settings"]):
        assert NEW <= set(step["data"])
        assert NEW <= set(step["data_description"])
    for step in (data["config"]["step"]["tariff"], data["options"]["step"]["init"]):
        assert "contracted_power" in step["data"]
        assert "contracted_power" in step["data_description"]


def test_pt_has_the_same_keys_as_en():
    assert keys(load("translations/pt.json")) == keys(load("translations/en.json"))


def test_en_is_the_same_as_strings():
    assert load("translations/en.json") == load("strings.json")
