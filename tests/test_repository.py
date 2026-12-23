"""Tests for the requirements of the HACS default list."""
from __future__ import annotations

import json
import subprocess

from conftest import PKG_DIR, ROOT


def test_no_links_to_the_old_fork_name():
    files = subprocess.check_output(["git", "ls-files"], cwd=ROOT, text=True).splitlines()
    old = "fapgomes/" + "portuguese_energy_price_tracker_ha_integration"
    texts = [f for f in files if f.endswith((".md", ".json", ".yml", ".py"))]
    assert [f for f in texts if old in (ROOT / f).read_text(encoding="utf-8")] == []


def test_brand_icon():
    assert (PKG_DIR / "brand" / "icon.png").is_file()


def test_manifest_keys_are_sorted():
    """hassfest wants domain and name first, then alphabetical order."""
    keys = list(json.loads((PKG_DIR / "manifest.json").read_text(encoding="utf-8")))
    assert keys == ["domain", "name", *sorted(set(keys) - {"domain", "name"})]
