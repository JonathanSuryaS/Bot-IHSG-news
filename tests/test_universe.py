import re
from datetime import date

import yaml

from brief import CONFIG_DIR
from quant.universe import clean_name, constituent_period, securities_from_config


def load():
    return yaml.safe_load((CONFIG_DIR / "universe.yaml").read_text())


def test_idx80_has_80_unique_codes():
    members = load()["members"]
    assert len(members) == 80
    assert len(set(members)) == 80
    assert all(re.fullmatch(r"[A-Z]{4}", c) for c in members)


def test_former_members_are_not_current_members():
    u = load()
    left = {c for group in u["former_members"] for c in group["codes"]}
    assert not left & set(u["members"])


def test_period_is_ordered():
    p = load()["period"]
    assert p["start"] < p["end"]


# Test 4: the real YAML file is consistent
def test_current_list_date_is_inside_the_period():
    u = load()
    assert u["period"]["start"] <= u["current_list_since"] <= u["period"]["end"]


# ---------- quant.universe, with a small fake config (no database, no internet) ----------

CFG = {"benchmark": "^JKSE", "index": "IDX80",
       "period": {"start": date(2026, 11, 2), "end": date(2027, 1, 29)},
       "current_list_since": date(2026, 11, 18),
       "members": ["BBRI", "BBCA"],
       "former_members": [{"codes": ["CUAN", "BBCA"]}]}   # BBCA twice on purpose


# Test 1: the list of stocks is built correctly
def test_securities_order_and_no_duplicates():
    rows = securities_from_config(CFG)
    assert [r["code"] for r in rows] == ["IHSG", "BBRI", "BBCA", "CUAN"]
    assert rows[0]["kind"] == "index" and rows[0]["yahoo_symbol"] == "^JKSE"
    assert rows[1]["yahoo_symbol"] == "BBRI.JK"


# Test 2: the membership period starts on the right date
def test_period_starts_at_mid_period_change():
    assert constituent_period(CFG) == (date(2026, 11, 18), date(2027, 1, 29))
    without = {k: v for k, v in CFG.items() if k != "current_list_since"}
    assert constituent_period(without) == (date(2026, 11, 2), date(2027, 1, 29))


# Test 3: company names are cleaned
def test_clean_name():
    assert clean_name("PT Bank Rakyat Indonesia (Persero) Tbk") == "Bank Rakyat Indonesia"
    assert clean_name("PT Alamtri Resources Indonesia Tbk.") == "Alamtri Resources Indonesia"
