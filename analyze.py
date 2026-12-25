# SUMMARY (line 1): km_since_service matters most (broke-down cars average 11,678 km vs 7,261), then avg_daily_km and load_factor (harder daily use).
# SUMMARY (line 2): total mileage and age do NOT matter: the two groups are identical on both, so a car breaks down from time since service and hard use, not from being old.
"""Rank cars by breakdown risk from fleet_history.csv (0 = safest, 100 = riskiest)."""

import pandas as pd

TARGET = "broke_down"
SEPARATION_MIN = 0.3        # |effect size| below this = the column does not really separate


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


df = pd.read_csv("fleet_history.csv")
columns = [c for c in df.columns if c not in ("car_id", TARGET)]
broke = df[TARGET]

# Step 1: compare cars that broke down with cars that did not, column by column.
rows = []
for col in columns:
    d = effect_size(df[col], broke)
    rows.append({
        "column": col,
        "broke_down_avg": df.loc[broke == 1, col].mean(),
        "healthy_avg": df.loc[broke == 0, col].mean(),
        "effect_size": d,
        "auc": auc(df[col], broke),
        "separates": abs(d) >= SEPARATION_MIN,
    })
comparison = pd.DataFrame(rows).set_index("column")
print("Step 1: broke-down vs healthy cars, column by column")
print(comparison.round(2).to_string())

# Step 2: score = weighted sum of the separating columns, each weighted by how well it
# separates (its effect size), then stretched to 0-100. No machine learning.
used = comparison[comparison["separates"]]["effect_size"]
standardised = (df[used.index] - df[used.index].mean()) / df[used.index].std()
raw = (standardised * used).sum(axis=1)
df["risk"] = 100 * (raw - raw.min()) / (raw.max() - raw.min())
print(f"\nStep 2: risk score built from {list(used.index)}, weights {used.round(2).to_dict()}")
print(f"        score separates the groups with AUC {auc(df['risk'], broke):.2f} (0.5 = useless, 1.0 = perfect)")

# Step 3: rank, highest risk first.
ranked = df.sort_values("risk", ascending=False)
print("\nStep 3: top 10 riskiest cars")
print(ranked[["car_id", "risk", *used.index, TARGET]].head(10).round(1).to_string(index=False))

# Data check: you cannot have driven more since a service than in total.
bad = int((df["km_since_service"] > df["odometer_km"]).sum())
print(f"\nNote: {bad} cars have km_since_service greater than odometer_km (impossible; worth checking).")
