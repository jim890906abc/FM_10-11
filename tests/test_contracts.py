"""Smoke tests for the shared contracts and configuration (owned by the integrator)."""

import pandas as pd
import pytest

from fm3 import config, schemas


def test_configs_load():
    assert config.instrument("MNQ")["tick_value"] == 0.5
    assert config.micro_for_research_root("NQ") == "MNQ"
    zones = config.load("zones")
    assert str(zones["dev"]["end"]) == "2023-12-31"
    ex = config.load("execution")
    assert ex["force_flat"] == "15:50" and ex["risk_per_trade_usd"] == 500


def test_only_micros_are_tradable():
    with pytest.raises(KeyError):
        config.instrument("NQ")


@pytest.mark.parametrize("spec", [schemas.BAR_COLUMNS, schemas.SIGNAL_COLUMNS, schemas.TRADE_COLUMNS])
def test_empty_frames_validate(spec):
    schemas.validate_columns(schemas.empty_frame(spec), spec)


def test_validate_rejects_missing_column():
    df = schemas.empty_frame(schemas.SIGNAL_COLUMNS).drop(columns=["stop_px"])
    with pytest.raises(ValueError):
        schemas.validate_columns(df, schemas.SIGNAL_COLUMNS)


def test_validate_rejects_wrong_dtype():
    df = schemas.empty_frame(schemas.SIGNAL_COLUMNS)
    df["side"] = pd.Series(dtype="float64")
    with pytest.raises(ValueError):
        schemas.validate_columns(df, schemas.SIGNAL_COLUMNS)
