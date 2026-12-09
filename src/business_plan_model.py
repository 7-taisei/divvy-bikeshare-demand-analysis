"""Business-plan model: value of better forecasting = fewer bike handlings for the same service level.
Simulation inputs: notebook 02 (test period). Cost-structure inputs: MLIT council documents (2017/2019 surveys; see BUSINESS_PLAN.md).
All yen amounts for the operator are PLACEHOLDERS to be replaced by company data.   usage: python src/business_plan_model.py
"""
import numpy as np, pandas as pd

# ---- (A) simulation curves (reduction rate of lost trips vs handlings/day) ----
H_hist = np.array([0, 250, 500, 1000, 2000, 4000.]);  R_hist = np.array([0, .263, .380, .479, .531, .539])   # historical-average forecast
H_lgb = np.array([0, 249, 499, 999, 1955.467, 2965.133]); R_lgb = np.array([0, .306, .441, .563, .624, .638])  # LightGBM forecast

def handlings_needed(level, H, R):
    """Smallest handlings/day reaching the given reduction level (linear interpolation); inf if the curve never gets there."""
    return float(np.interp(level, R, H)) if level <= R.max() else np.inf

print("同じサービス水準（機会損失の削減率）に必要な再配置台数：LightGBM vs 過去平均ベース")
rows = []
for h in [249, 499, 999]:
    lvl = float(np.interp(h, H_lgb, R_lgb)); need = handlings_needed(lvl, H_hist, R_hist)
    rows.append({"LightGBM の台数/日": h, "達成する削減率": f"{lvl:.0%}", "過去平均で必要な台数/日": "到達できない" if np.isinf(need) else round(need),
                 "削減できる台数": "—" if np.isinf(need) else f"{1 - h/need:.0%}"})
print(pd.DataFrame(rows).to_string(index=False))

# ---- (B) what does that mean for total running cost? (MLIT: rebalancing = 30-40% of running cost; Poroclu 26%) ----
print("\n運営費全体に占める削減幅 = 再配置費の割合 × 再配置台数の削減率（取り扱い台数に比例して費用が変わると仮定）")
tab = []
for share in [0.26, 0.30, 0.40]:
    tab.append({"再配置費の割合": f"{share:.0%}", **{f"台数削減 {s:.0%}": f"{share*s:.1%}" for s in [0.10, 0.27, 0.38]}})
print(pd.DataFrame(tab).set_index("再配置費の割合").to_string())

# ---- (C) internal build: net annual benefit by annual rebalancing spend R and realised saving s ----
TEAM, INFRA = 30e6, 3e6          # placeholders: 3 FTE x 10M yen fully loaded, infrastructure
cost = TEAM + INFRA
print(f"\n【自社で内製する場合】年間の純便益（百万円/年）＝ R × 実現削減率 − 内製コスト{cost/1e6:.0f}百万円（3人×1,000万円＋基盤300万円。仮置き）")
Rs = [50, 100, 200, 400, 800]; ss = [0.05, 0.10, 0.15, 0.25]
g = pd.DataFrame([[R * s - cost / 1e6 for s in ss] for R in Rs], index=[f"R={R}百万円" for R in Rs], columns=[f"削減 {s:.0%}" for s in ss]).round(0).astype(int)
print(g.to_string())
print("損益分岐となる年間再配置費 R（百万円）：", {f"{s:.0%}": round(cost / 1e6 / s) for s in ss})

# ---- (D) external SaaS: break-even number of ports ----
print("\n【外部に提供する場合（参考）】損益分岐に必要なポート数（価格＝ポート当たり年額）")
for price in [6000, 12000, 24000]:
    print(f"  ポート当たり年額 {price:,}円 → チーム費 4,000万円＋基盤 300万円を賄うのに 約 {round((40e6+3e6)/price):,} ポート")
