# Divvy Bike-Share Demand & Rebalancing Analysis

**シェアサイクルの利用動向と気象・空間要因の分析 — Chicago Divvy 約550万件のデータから「自転車の偏在問題」を読み解く**

[English](#english) | 日本語

![monthly](images/fig1b_monthly_vs_temp.png)

## 概要

ポート型シェアサイクルで日常的に起きる **「行ったら自転車がない / 返したいのに満車」** という偏在問題を、オープンデータで定量的に分析したプロジェクトです。
国内サービス（LUUP など）の個別乗降データは非公開のため、同じポート型で公開データが充実している **Chicago Divvy**（2025年5月〜2026年4月、約570万トリップ）を対象にしました。気象データ（Open-Meteo）・祝日・ステーション座標を組み合わせ、3つの問いに答えています。

| 問い | 手法 | 結果（要点） |
|---|---|---|
| **Q1** 利用量を左右する気象・時間要因は？ | 可視化・相関分析・重回帰 | 気温が支配的（相関 **+0.90**、標準化係数 +7,060 件/日）。Test **R² = 0.874** |
| **Q2** 利用パターンでステーションを分類すると？ | 時間帯別利用比率 → **K-means (k=3)** | 3タイプに分類。ビジネス街集中型がループ地区（中心業務地区）に地理的に集中 |
| **Q3** 出発・到着の非対称性から偏在をどう捉える？ | 純流量・OD分析・再配置優先度スコア | 平日は 7時に流入超 / 17–18時に流出超。補充・回収が必要な駅をスコアで順位付け |

## 主な分析結果

### Q1. 利用量は「気温」でほぼ決まる。ただし時間帯パターンは平日/週末で別物

- 日次利用件数と気温の相関は **+0.90**（風速 −0.43、降水量 −0.14、週末 −0.02、祝日 −0.08）
- 重回帰（8:2 分割、Train R² 0.877 / Test R² 0.874、過学習なし）。気温²項を加えても精度は改善せず（ΔR² = −0.0009）。観測範囲は約 −20〜30℃で、散布図では高温側でやや頭打ちに見えるため、より高温の地域では要再検証
- 週末フラグの係数はほぼ 0（−51）だが、曜日×時間帯ヒートマップでは **平日=朝夕の二山型 / 週末=昼のなだらかな一山型** と全く違う。→ 日次合計だけでなく **時間帯別の需要予測が必要** という示唆

| 気温と利用件数の相関行列 | 曜日 × 時間帯 |
|---|---|
| ![corr](images/fig4_corr.png) | ![heatmap](images/fig7_heatmap_dow_hour.png) |

| 重回帰の係数 | 予測値 vs 実測値 |
|---|---|
| ![coef](images/fig5_coef.png) | ![pred](images/fig6_pred.png) |

### Q2. 利用パターンだけで、街の機能（ビジネス街など）が浮かび上がる

692 駅（総利用 500 件以上）の「平日/週末 × 24時間」の利用比率（48次元）を標準化して K-means にかけ、エルボー法で k=3 を選択。

| クラスタ | 駅数 | 特徴 | 代表駅 |
|---|---|---|---|
| ビジネス街集中型 | 96 | 平日夕方（16〜18時）に突出（朝にも小さな山）、週末はほぼ利用なし | Canal St & Madison St など |
| 住宅街複合型 | 152 | 平日は朝夕の二山、週末も一定の利用 | Wells St & Concord Ln など |
| 観光・汎用型 | 444 | 平日朝が高く、週末昼も安定して利用 | Navy Pier など |

位置情報は一切使っていないにもかかわらず、ビジネス街集中型が **ループ地区に集中** する地理的に妥当な結果になりました。クラスタ間OD行列でもビジネス街 ⇄ 観光・汎用型が互いに約37万件とほぼ対称で、通勤往復という解釈と整合します。

![cluster profile](images/fig10_cluster_profile.png)

🗺️ **インタラクティブ地図**: [ステーションのクラスタ分布](https://7-taisei.github.io/divvy-bikeshare-demand-analysis/maps/station_cluster_map.html) ／ [主要ODフロー（上位50ペア）](https://7-taisei.github.io/divvy-bikeshare-demand-analysis/maps/od_flow_map.html)（GitHub Pages）

### Q3. 偏在の構造を定量化し、再配置の優先順位まで落とし込む

- ステーション×時間帯の **純流量（出発数 − 到着数）**：平日は 7時台に流入超（約 −6 件）、17〜18時台に流出超（約 +10 件）。週末はほぼ均衡
- OD分析（236,867 ペア）：上位ルートは大学キャンパス内の往復（Univ. of Chicago 周辺など）と湖岸の観光ルートが占める
- **再配置優先度スコア = |純流量| × log(総利用件数)** で、偏りが大きく利用も多い駅を上位化

| 区分 | 駅（スコア上位） |
|---|---|
| 補充が必要（流出超） | Columbus Dr & Randolph St (+2,253), Wells St & Huron St (+1,899), Field Museum (+2,051) |
| 回収が必要（流入超） | Franklin St & Monroe St (−2,547), St. Clair St & Erie St (−2,376), LaSalle St & Jackson Blvd (−1,418) |

補充・回収が必要な駅が中心部で近接して分布しており、**長距離輸送より近隣駅間の短距離再配置が効率的**になりうる、という運用上の示唆を得ました。

| 時間帯別の平均純流量 | クラスタ間 OD 行列 |
|---|---|
| ![netflow](images/fig_netflow_hourly.png) | ![od cluster](images/fig_od_cluster.png) |

🗺️ **インタラクティブ地図**: [再配置優先度マップ](https://7-taisei.github.io/divvy-bikeshare-demand-analysis/maps/rebalancing_priority_map.html)（赤=補充、青=回収、円の大きさ=優先度）

## データと前処理

| データ | 内容 | 入手 |
|---|---|---|
| Divvy Trip Data | 2025-05〜2026-04 の月次CSV 12ファイル、**5,697,455 行** | [公式S3](https://divvy-tripdata.s3.amazonaws.com/index.html)（Lyft Bikes and Scooters, LLC 提供） |
| 気象 | 日次の平均気温・降水量合計・最大風速（シカゴ 41.85, −87.65） | [Open-Meteo Historical Weather API](https://open-meteo.com)（キー不要） |
| 祝日 | イリノイ州の祝日 13 日 | [`holidays`](https://github.com/vacanza/python-holidays) |

- 乗車時間 1 分未満・24 時間超を除外（**161,778 件、約 2.8%** → 5,535,677 件）
- 5月ファイルに混入していた 4/30 分を除き、**365 日**（2025-05-01〜2026-04-30）の日次テーブルに集計して気象と結合（欠損 0）
- 生データは容量・配布条件の都合でこのリポジトリには含めていません（取得方法は [`data/README.md`](data/README.md)）

## 分析上の注意（限界）

- **対象はシカゴ1都市・1年分**です。東京・大阪など日本の都市にそのまま一般化はできません（特に 35℃超の夏季に気温の非線形効果が出る可能性は未検証）。
- 到着ステーション名が欠損しているトリップが約 **21%**（1,157,898 件）あります。純流量は「出発数 − 到着数」のため、**絶対値ではなく駅間・時間帯間の相対比較**として読むのが適切です。
- 月を数値（1〜12）として線形モデルに入れており、季節性の表現としては単純化しています。気温と学期サイクルは時期が重なるため、大学周辺の需要変動（学術カレンダー効果）は気温と分離できていません（ノートブック後半に探索的な集計あり）。
- クラスタ名（ビジネス街集中型など）は時間帯プロファイルと立地からの**解釈**であり、クラスタリング自体が与えたラベルではありません。

### 今後の展望

1. 気温の影響を除いた学術カレンダー効果の定量化
2. 「何時に何台動かすか」の時間帯別最適再配置（線形計画法・強化学習）
3. 前日実績や気温差を加えたランダムフォレスト等による翌日需要予測

## リポジトリ構成

```
├── notebooks/divvy_bikeshare_analysis.ipynb   # 分析ノートブック（実行結果つき・Google Colab 用）
├── images/                                    # ノートブックから書き出した図
├── docs/                                      # GitHub Pages（インタラクティブ地図）
│   ├── index.html
│   └── maps/*.html
├── data/README.md                             # データの取得方法
└── requirements.txt
```

## 再現方法

ノートブックは Google Colab 上（Google Drive マウント）で作成しました。ローカルで実行する場合は、`BASE` のパスを書き換え、Divvy の CSV を `data/raw/` に置いてください。

```bash
pip install -r requirements.txt
jupyter lab notebooks/divvy_bikeshare_analysis.ipynb
```

**使用技術**: Python / pandas / NumPy / scikit-learn（LinearRegression, K-means）/ matplotlib / seaborn / folium / Open-Meteo API

> 本プロジェクトは大学の授業（データハンドリング）の期末課題をもとに、公開用に再構成したものです。

---

<a id="english"></a>

# English

## Summary

Bike-share operators constantly face the **rebalancing problem**: stations that are empty when you want a bike, or full when you want to return one. This project analyzes one year of **Chicago Divvy** trip data (May 2025 – Apr 2026, ~5.7M trips) together with weather and holiday data to understand demand drivers, classify stations by usage pattern, and rank stations for rebalancing.

The motivation comes from my own daily use of Japan's LUUP e-bike/e-scooter share service, whose trip data is not public; Divvy is a comparable station-based system with open data.

## Key findings

| Question | Method | Result |
|---|---|---|
| Q1. What drives daily demand? | Correlation, multiple regression | Temperature dominates (r = **+0.90**); test **R² = 0.874**. A temperature² term did not help (ΔR² = −0.0009). Weekday vs. weekend daily totals are similar, but hourly patterns differ sharply (two commuter peaks vs. one midday hump) → hourly demand forecasting matters. |
| Q2. Can stations be grouped by usage pattern? | 48-dim hourly usage ratios → K-means (k = 3) | 3 types: business-district (96 stations), mixed residential (152), tourist/general (444). Using time profiles only, the business cluster concentrates in the Chicago Loop. |
| Q3. How does the imbalance look? | Net flow (departures − arrivals), OD analysis, priority score | Weekdays: net inflow ≈ 7 am, net outflow ≈ 5–6 pm. Priority score = \|net flow\| × log(total trips) ranks stations needing restocking (e.g., Columbus Dr & Randolph St) or pickup (e.g., Franklin St & Monroe St). Restock/pickup stations sit close together downtown, suggesting short-distance rebalancing. |

Interactive maps (GitHub Pages): station clusters, top-50 OD flows, rebalancing priority — see the links above.

## Data & caveats

- Divvy trips: 5,697,455 rows → 5,535,677 after removing trips < 1 min or > 24 h (2.8%); aggregated to 365 days and 692 stations (≥ 500 trips).
- Weather: Open-Meteo Historical API. Holidays: `holidays` (Illinois).
- Raw data is **not** included; see [`data/README.md`](data/README.md).
- Limitations: single city and a single year; ~21% of trips have no end-station name, so net flow is best read as a *relative* indicator; month is encoded as a number in a linear model; cluster names are interpretations of the profiles.

## Reproduce

Developed on Google Colab. To run locally: `pip install -r requirements.txt`, place the monthly Divvy CSVs in `data/raw/`, set `BASE` in the notebook, and open `notebooks/divvy_bikeshare_analysis.ipynb`.

*Built on coursework (Data Handling, final project), reorganized for public sharing.*
