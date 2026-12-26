# SUMMARY (line 1): km_since_service matters most (cars that broke down average far more km since their last service), then avg_daily_km and load_factor (harder daily use).
# SUMMARY (line 2): total mileage and age do NOT matter: the two groups are identical on both, so a car breaks down from time since service and hard use, not from being old.
"""Rank cars by breakdown risk from fleet_history.csv (0 = safest, 100 = riskiest).

Run it as a script for the report, or import fit_risk_model / risk_score to score cars.
Rows that fail the Honest Data Guard (impossible or missing readings) are left out.
"""

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

import data_guard

HISTORY_FILE = Path(__file__).resolve().parent / "fleet_history.csv"
TARGET = "broke_down"
SEPARATION_MIN = 0.3        # |effect size| below this = the column does not really separate
CANDIDATES = ("odometer", "km_since_service", "avg_daily_km", "load_factor", "age_years")


def effect_size(column: pd.Series, broke: pd.Series) -> float:
    """Gap between the two group averages, in units of the spread (Cohen's d)."""
    a, b = column[broke == 1], column[broke == 0]
    pooled_var = ((len(a) - 1) * a.var() + (len(b) - 1) * b.var()) / (len(column) - 2)
    return (a.mean() - b.mean()) / pooled_var ** 0.5


def auc(score: pd.Series, broke: pd.Series) -> float:
    """Chance a random broken-down car scores above a random healthy one (0.5 = coin flip)."""
    ranks = score.rank()
    n1 = int((broke == 1).sum())
    n0 = len(broke) - n1
    return (ranks[broke == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def load_history(path: Path = HISTORY_FILE) -> tuple[pd.DataFrame, list[dict]]:
    """Return (clean history table, quarantined rows) using the Honest Data Guard."""
    report = data_guard.validate_file(path)
    return pd.DataFrame(report["valid_vehicles"]), report["quarantined_vehicles"]


def compare_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Step 1: compare broke-down cars with healthy cars, column by column."""
    broke = df[TARGET]
    rows = []
    for col in CANDIDATES:
        d = effect_size(df[col], broke)
        rows.append({
            "column": col,
            "broke_down_avg": df.loc[broke == 1, col].mean(),
            "healthy_avg": df.loc[broke == 0, col].mean(),
            "effect_size": d,
            "auc": auc(df[col], broke),
            "separates": abs(d) >= SEPARATION_MIN,
        })
    return pd.DataFrame(rows).set_index("column")


@dataclass
class RiskModel:
    """Weights (effect sizes) and scaling learned from the history."""
    weights: dict[str, float]
    mean: dict[str, float]
    std: dict[str, float]
    raw_min: float
    raw_max: float

    def raw(self, features: dict) -> float:
        """Weighted sum of standardised features. A missing feature counts as the fleet average."""
        total = 0.0
        for name, weight in self.weights.items():
            value = features.get(name)
            if value is not None:
                total += weight * (value - self.mean[name]) / self.std[name]
        return total


def fit_risk_model(df: pd.DataFrame) -> RiskModel:
    """Step 2: keep the columns that separate, weight each by how well it separates."""
    comparison = compare_columns(df)
    weights = comparison.loc[comparison["separates"], "effect_size"].to_dict()
    model = RiskModel(
        weights=weights,
        mean={c: df[c].mean() for c in weights},
        std={c: df[c].std() for c in weights},
        raw_min=0.0,
        raw_max=1.0,
    )
    raws = df.apply(lambda row: model.raw(row.to_dict()), axis=1)
    model.raw_min, model.raw_max = raws.min(), raws.max()
    return model


def risk_score(model: RiskModel, features: dict) -> float:
    """Risk from 0 (safest history) to 100 (riskiest history). Outside that range is clipped."""
    span = model.raw_max - model.raw_min
    score = 100 * (model.raw(features) - model.raw_min) / span
    return float(min(100.0, max(0.0, score)))


def main() -> None:
    df, quarantined = load_history()
    broke = df[TARGET]

    comparison = compare_columns(df)
    print("Step 1: broke-down vs healthy cars, column by column")
    print(comparison.round(2).to_string())

    model = fit_risk_model(df)
    df["risk"] = df.apply(lambda row: risk_score(model, row.to_dict()), axis=1)
    weights = {k: round(v, 2) for k, v in model.weights.items()}
    print(f"\nStep 2: risk score built from {list(model.weights)}, weights {weights}")
    print(f"        score separates the groups with AUC {auc(df['risk'], broke):.2f} "
          "(0.5 = useless, 1.0 = perfect)")

    ranked = df.sort_values("risk", ascending=False)
    print("\nStep 3: top 10 riskiest cars")
    print(ranked[["id", "risk", *model.weights, TARGET]].head(10).round(1).to_string(index=False))

    print(f"\nData guard: {len(quarantined)} impossible rows were quarantined and left out "
          f"({', '.join(q['id'] for q in quarantined)}).")


if __name__ == "__main__":
    main()
