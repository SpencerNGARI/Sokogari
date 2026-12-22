"""Shared helpers for the Phase 5 ML methodology demos.

SYNTHETIC-DATA NOTICE: yard sales, days-to-sale and payment/default outcomes are SIMULATED
(src/sim). Models here demonstrate methodology only. Nothing in them is evidence of real-world
predictive lift, and no feature effect should be read as causal.
"""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import mlflow  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import shap  # noqa: E402
from sklearn.compose import ColumnTransformer  # noqa: E402
from sklearn.impute import SimpleImputer  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import OneHotEncoder, StandardScaler  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "data" / "warehouse" / "sokogari.duckdb"
ARTIFACTS = ROOT / "artifacts"
MLFLOW_DIR = ARTIFACTS / "mlflow"
SEED = 2026

CAVEAT = ("**SYNTHETIC DATA CAVEAT:** all yard sales, days-to-sale and payment/default outcomes come from the "
          "Sokogari simulator (`is_simulated = true`). These models demonstrate methodology only: no real-world "
          "predictive lift or causal effect is claimed, and results mostly reflect the simulator's own assumptions.")


def query(sql: str) -> pd.DataFrame:
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


def setup_mlflow(experiment: str) -> None:
    MLFLOW_DIR.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(f"sqlite:///{(MLFLOW_DIR / 'mlflow.db').as_posix()}")
    if mlflow.get_experiment_by_name(experiment) is None:
        mlflow.create_experiment(experiment, artifact_location=(MLFLOW_DIR / "artifacts").as_uri())
    mlflow.set_experiment(experiment)


def preprocessor(num: list[str], cat: list[str], scale: bool) -> ColumnTransformer:
    num_steps = [("imp", SimpleImputer(strategy="median"))] + ([("sc", StandardScaler())] if scale else [])
    return ColumnTransformer([
        ("num", Pipeline(num_steps), num),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="constant", fill_value="missing")),
                          ("oh", OneHotEncoder(handle_unknown="ignore", sparse_output=False))]), cat),
    ])


def group_names(prep: ColumnTransformer, num: list[str], cat: list[str]) -> tuple[list[str], list[str]]:
    """Transformed column names and the original feature each one belongs to."""
    names = list(prep.get_feature_names_out())
    groups = []
    for n in names:
        base = n.split("__", 1)[1]
        groups.append(next((c for c in cat if base.startswith(c + "_")), base))
    return names, groups


def shap_by_feature(shap_values: np.ndarray, groups: list[str]) -> pd.Series:
    """Mean |SHAP| per original feature (one-hot columns summed per row first)."""
    df = pd.DataFrame(shap_values, columns=groups)
    return df.T.groupby(level=0).sum().T.abs().mean().sort_values(ascending=False)


def shap_summary_plot(shap_values, X, names, path: Path, title: str) -> None:
    plt.figure()
    shap.summary_plot(shap_values, X, feature_names=names, show=False, max_display=12)
    plt.title(title, fontsize=9)
    plt.tight_layout()
    plt.savefig(path, dpi=130)
    plt.close()


def importance_bar(series: pd.Series, path: Path, title: str, top: int = 10) -> None:
    s = series.head(top)[::-1]
    plt.figure(figsize=(6, 4))
    plt.barh(s.index, s.values)
    plt.xlabel("mean |SHAP| (original features)")
    plt.title(title + "\n(SIMULATED data)", fontsize=9)
    plt.tight_layout()
    plt.savefig(path, dpi=130)
    plt.close()
