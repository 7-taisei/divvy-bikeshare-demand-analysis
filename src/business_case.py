"""Unit economics for the rebalancing + event/season proposals.
All simulation inputs are the numbers printed by notebooks 02 and 03; all money figures are ASSUMPTIONS (placeholders to be replaced
by an operator's own data). usage: python src/business_case.py [daily_counts.pkl]
"""
import sys
import numpy as np, pandas as pd

# ---- (A) Simulation results, notebook 02 (test period 2026-03/04, LightGBM, 3 rounds 5h/11h/16h) ----
sim = pd.DataFrame({"handlings": [0, 249, 499, 999, 1955.467, 2965.133],
                    "failures": [241.55, 167.60, 135.067, 105.633, 90.783, 87.40]})
sim["recovered"] = sim["failures"].iloc[0] - sim["failures"]
sim["avg_eff"] = sim["recovered"] / sim["handlings"].replace(0, np.nan)
sim["marg_eff"] = sim["recovered"].diff() / sim["handlings"].diff()
print("シミュレーション（635駅・1日平均）: 取扱台数あたりの回収件数")
print(sim.round(3).to_string(index=False))

# ---- (B) Assumed economics (placeholders!) ----
def net_per_day(value_per_trip, recapture, cost_per_handling, tbl=sim):
    gross = value_per_trip * recapture * tbl["recovered"]
    return gross - cost_per_handling * tbl["handlings"]

print("\n損益分岐：1 回の取り扱いの費用がいくら以下なら黒字か（= 回収1件の価値 × 取扱あたり回収件数）")
rows = []
for v, r in [(150, 0.5), (300, 0.5), (300, 0.8), (500, 0.8)]:
    rows.append({"回収1件の価値（円）=運賃×再獲得率": f"{v}×{r:g} = {v*r:.0f}",
                 "最初の250台（平均）": v * r * sim.loc[1, "avg_eff"], "〜500台（限界）": v * r * sim.loc[2, "marg_eff"],
                 "〜1,000台（限界）": v * r * sim.loc[3, "marg_eff"], "〜2,000台（限界）": v * r * sim.loc[4, "marg_eff"]})
BE = pd.DataFrame(rows).set_index("回収1件の価値（円）=運賃×再獲得率").round(0).astype(int)
print(BE.to_string())

print("\n1日あたりの純便益（円）と最適予算：運賃を 300 円・再獲得率 0.5 とした場合")
grid = []
for c in [25, 50, 100, 200, 400]:
    net = net_per_day(300, 0.5, c)
    j = int(net.idxmax())
    grid.append({"1回の取り扱い費用（円）": c, **{f"{int(h):,}台": round(n) for h, n in zip(sim["handlings"], net)},
                 "最適な予算": f"{int(sim.loc[j, 'handlings']):,}台" if net.iloc[j] > 0 else "実施しない（赤字）"})
print(pd.DataFrame(grid).set_index("1回の取り扱い費用（円）").to_string())

print("\n感度：最適な（黒字となる）取扱台数 × 年間純便益（円/年、635駅規模、365日）")
sens = []
for vr in [100, 150, 240]:
    for c in [25, 50, 100, 200]:
        net = net_per_day(vr, 1.0, c); j = int(net.idxmax())
        sens.append({"回収1件の価値": vr, "取扱費用": c, "最適台数/日": int(sim.loc[j, "handlings"]), "年間純便益(百万円)": round(net.iloc[j] * 365 / 1e6, 1)})
print(pd.DataFrame(sens).pivot(index="取扱費用", columns="回収1件の価値", values="年間純便益(百万円)").to_string())

print("\n転用の目安：自社の機会損失率が Chicago（1.27%）の m 倍なら、回収件数も約 m 倍と仮定（線形スケールは仮定）")
mult = []
for m in [1, 2, 4, 8]:
    mult.append({"機会損失率(Chicago比)": f"{m}倍（{1.27*m:.1f}%）", "損益分岐の取扱費用（円）：最初の250台": round(300 * 0.5 * sim.loc[1, "avg_eff"] * m),
                 "〜500台（限界）": round(300 * 0.5 * sim.loc[2, "marg_eff"] * m), "〜1,000台（限界）": round(300 * 0.5 * sim.loc[3, "marg_eff"] * m)})
print(pd.DataFrame(mult).set_index("機会損失率(Chicago比)").to_string())

# ---- (C) Events / seasons (notebook 03) ----
path = sys.argv[1] if len(sys.argv) > 1 else "daily_counts.pkl"
d = pd.read_pickle(path).set_index("date")
ev = {"Chicago Marathon": ("2025-10-12", 0.59, 0.51, 0.68), "Lollapalooza": ("2025-07-31", 0.19, 0.11, 0.27)}
print("\nイベントによる追加トリップ（日次モデルの推定効果から逆算）")
for k, (day, e, lo, hi) in ev.items():
    if k == "Lollapalooza":
        days = pd.date_range("2025-07-31", "2025-08-03"); n = d.loc[days, "trips"]
    else:
        n = d.loc[[pd.Timestamp(day)], "trips"]
    extra = lambda e_: float((n - n / (1 + e_)).sum())
    print(f"{k}: 実績 {int(n.sum()):,} トリップのうち 約 {extra(e):,.0f}（{extra(lo):,.0f}〜{extra(hi):,.0f}）が追加分 → 運賃 300 円で約 {extra(e)*300/1e4:,.0f} 万円")

print("\n大学が休みの期間の落ち込み（キャンパス周辺・休み期間の1日あたり減少トリップ）")
for z, e in [("UChicago", -0.72), ("Northwestern", -0.80), ("UIC", -0.40)]:
    s = d[f"zone_{z}"]
    print(f"{z}: 授業期間の平均 約 {s[s.index >= '2025-10-01'].median():.0f} 件/日 → 休み期間は {e:+.0%} 水準（半径800m内の出発数）")
