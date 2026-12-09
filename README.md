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
| **続編** 偏在をどう解決する？ | LightGBM 需要予測 → 予算つき最適配分 → 実ログでシミュレーション | 1日1,000台（朝・昼・夕方前の3回）の再配置で機会損失を **約56%削減**。夕方ピークは未解決 |
| **続編2** 何が利用を動かす？ | 気象・曜日・**学術カレンダー**・イベントの GLM＋Shapley 分解、キャンパス周辺の対照地域比較＋プラセボ検定 | 変動の約94%を説明（気温・日照 62%、降水 12%、学校・大学の休み 8%）。**大学周辺は休み期間に −72%（UChicago）／−80%（Northwestern）** |
| **事業提案** | 上記を事業の意思決定に落とし込み（仮置きの前提つきユニットエコノミクス） | [**事業提案書**](BUSINESS_PROPOSAL.md)：再配置は単独では赤字になりうる（取り扱い 1 回 ≲45 円が必要）→ 絞り込み・巡回への相乗り・運用計画への展開を提案 |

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

## 続編：需要予測 → 再配置の最適化（「どう解決するか」）

前編で見えた偏在（朝にビジネス街へ流入、夕方に流出）に対し、**限られた作業量でどこまで機会損失（貸出不可＋返却不可）を減らせるか**を、需要予測と最適化で検証しました（[`notebooks/02_demand_forecast_and_rebalancing.ipynb`](notebooks/02_demand_forecast_and_rebalancing.ipynb)）。

**手法**：LightGBM で 635 駅×時間帯の出発・到着を予測 → 予測流量から各駅の「不足・満車の期待損失」を見積もり（正規近似、凸・分離可能）→ 予算内で損失がもっとも減る駅から 1 台ずつ動かす貪欲法（この構造では最適）→ **学習に使っていない 2026 年 3〜4 月の実際の乗降ログ（分単位）でシミュレーション**して評価。

| 結果（テスト期間 60 日） | |
|---|---|
| 再配置なしの機会損失 | 約 **242 件/日**（全乗降の約 1.3%） |
| 最適化＋LightGBM（1 日 1,000 台を取り扱う・3 ラウンド） | **−56%**（約 136 件/日の削減）／2,000 台で −62% |
| 同じ予算で「過去平均」を予測に使った場合 | −48%（予測モデルの上乗せ約 8 ポイント） |
| 完全予測を仮定した上限 | −81%（予算 2,000 台で −91%） |
| ラウンド数の効果 | 2 回（5 時・13 時）では −52% で頭打ち → 夕方前を足した 3 回（5 時・11 時・16 時）で 2,000 台まで伸びる |
| 今の偏りを 50% に戻すだけのルール | 効かない（1,000 台で −8%＝悪化、4,000 台でようやく +5%） |
| 効果が大きい場所 | ビジネス街集中型 −71%（108.5→31.6 件/日）、時間帯は 8〜9 時台 |

![budget curve](images/p2_fig2_budget_curve.png)

| 予測精度 | いつ・どこで効くか |
|---|---|
| ![forecast](images/p2_fig1_forecast.png) | ![when where](images/p2_fig3_when_where.png) |

- 予測の精度（WAPE）は 0.84 で、「直近週と同じ時間」(1.03) や「過去平均」(1.08) より良好。日次の合計誤差は約 16%。
- 予算を増やすと効果は伸びるが逓減する（1 台あたりの回避件数：250 台で 0.30 → 1,000 台で 0.14 → 2,000 台で 0.08）。完全予測との差（約 25 ポイント）は**予測精度の伸びしろ**。
- 最適化が出した **平日朝 5 時の事前配置**：ビジネス街集中型の駅から約 195 台を回収し、観光・汎用型の駅に約 88 台を補充（[地図](https://7-taisei.github.io/divvy-bikeshare-demand-analysis/maps/morning_positioning_plan.html) ／ [CSV](docs/morning_positioning_plan.csv)）。
- **未解決**：夕方前（16 時）のラウンドを足しても、18 時台の夕方ピークは 13.6 → 11.1 件/日と改善が小さい。帰宅ラッシュ向けの対策（台数配分・時刻の見直し）が次の課題。ラウンド時刻は検証期間（2 月＝冬）で選んだ点にも注意。

> **シミュレーションであり、実運用での検証ではありません。** 朝の在庫を定員の 50% にリセットする仮定、定員が公開フィードの現在値である点、天気予報を完全と仮定した点、回収台数と補充台数の保存則を課していない点、トラックの経路・時間が未考慮な点、ドックレスのトリップ（全体の約 27%）が対象外である点が結果に影響します。詳細はノートブック末尾に記載しています。

## 続編2：要因分析（天候・曜日・学術カレンダー・イベント）

前編の限界だった「気温と学期サイクルが重なり、**学術カレンダーの効果を気温と分離できない**」を、キャンパス周辺と市内ほかの地域を比べる方法で分離しました（[`notebooks/03_factor_analysis.ipynb`](notebooks/03_factor_analysis.ipynb)）。学術カレンダー・イベントの日付は、**公式カレンダー・報道で確認できたものだけ**を使い、出典はノートブックに記載しています。

| 結果 | 内容 |
|---|---|
| 変動の説明（日次利用件数、Shapley 分解、説明率 94%） | 気温・日照 **62%**／降水・降雪 12%／学校・大学の休み 8%／湿度・雲量 7%／風 7%／イベント 2.5%／曜日 1.5%／祝日 0.2% |
| 曜日は全体では小さく見えるが… | 会員（平日が多い）と非会員（週末が多い）で**逆向きに動くため打ち消し合う**。区分別では寄与が 7〜8% |
| 学術カレンダー（キャンパス半径 800m、市内ほかを対照） | 休み期間に **UChicago −72%、Northwestern −80%、UIC −40%（冬休みのみ）**。気象を調整しても大きさはほぼ同じで、休み日程をずらしたプラセボでは再現されない |
| 気象 what-if（基準日＝水曜・約 12℃） | 通勤時間帯の雨 5mm で −19%、気温 25℃ で +49%、0℃ で −55%、風 +10km/h で −9% |
| 会員と非会員 | 気温 25℃ で会員 +35%・非会員 +79%。土曜は会員 −24%・非会員 +69% |
| イベント | Chicago Marathon（10/12）+59%、Lollapalooza +19%。他の 5 イベントは小さい |

![factors](images/p3_fig1_factor_importance.png)

| キャンパス周辺（学期の効果） | 気温の効果（会員 vs 非会員） |
|---|---|
| ![campus](images/p3_fig4_campus_calendar.png) | ![temperature](images/p3_fig3_temperature_by_segment.png) |

> **注意**：1 都市・1 年のデータで、観察データの関連の分析です（因果ではありません）。UIC は冬休みのみ、DePaul・Loyola・IIT は学期日程を確認できず対象外。全体モデルの「学校・大学の休み」には年末年始の影響が混ざる可能性があり、純粋な学期効果はキャンパス別分析のほうが信頼できます。

## 事業提案：国内のポート型シェアサイクル／マイクロモビリティ事業者へ

[**BUSINESS_PROPOSAL.md**](BUSINESS_PROPOSAL.md) に、上の分析を事業に落とし込んだ提案をまとめました。要点：

- **再配置は「単独では赤字になりうる」**：1 日 1,000 台の再配置で機会損失を 56% 減らせても、取り扱い 1 台あたりに回収できる利用は 0.14 件。運賃 300 円・再獲得率 50% の**仮置き**では、**1 回の取り扱い費用が 45 円（最初の 250 台）以下でないと赤字**。シカゴの機会損失率は 1.3% と低く、自社の水準で逆転しうるかが論点。
- そこで、①機会損失の**見える化（Phase 0）**、②**効果の大きい駅・時間帯への絞り込み**と、バッテリー交換の巡回への**相乗り**、③同じ予測基盤を**人員・車両計画**、**キャンパス連動のポート運用**、**利用者区分別の需要づくり**・イベント対応にも使う、という段階導入を提案。
- 金額はすべて仮置き（自社データで置き換える前提）。判断基準（Go/No-Go）と A/B 試験の設計も記載。

### 事業計画と提言：[**BUSINESS_PLAN.md**](BUSINESS_PLAN.md)

- **勝ち筋は「売上増」ではなく「同じサービス品質を、より少ない再配置で」**：同じ機会損失の削減率に必要な再配置台数が、過去平均ベースより **27〜38% 少ない**（シミュレーション）。再配置費がランニングコストの 3〜4 割を占める（国土交通省資料、2019 年調査）ので、運営費の約 3〜15% の削減に相当。
- **採算ライン**：内製（仮置き 3,300 万円/年）が成立するのは、**年間の再配置費が約 1.3 億円以上（削減 25%）〜3.3 億円以上（削減 10%）**。小規模事業者は外部サービス／共同利用が現実的。
- 提言：①コスト削減の道具として投資判断 ②Phase 0（30 日の実測）から小さく開始 ③需要上位ポートの大型化・充電装置と組み合わせる ④90 日の Go/No-Go 基準を事前に合意 ⑤偏りを均すだけのルールの拡大や台数だけを増やす運用はしない。

## データと前処理

| データ | 内容 | 入手 |
|---|---|---|
| Divvy Trip Data | 2025-05〜2026-04 の月次CSV 12ファイル、**5,697,455 行** | [公式S3](https://divvy-tripdata.s3.amazonaws.com/index.html)（Lyft Bikes and Scooters, LLC 提供） |
| 気象 | 日次の平均気温・降水量合計・最大風速（シカゴ 41.85, −87.65）。続編 2 では体感温度・湿度・降雪・雲量・突風・日照時間・通勤時間帯の降水も使用 | [Open-Meteo Historical Weather API](https://open-meteo.com)（キー不要） |
| 祝日 | イリノイ州の祝日 13 日 | [`holidays`](https://github.com/vacanza/python-holidays) |
| 学術カレンダー・イベント | UChicago／Northwestern／UIC／CPS の休み期間、市内大型イベント 7 件 | 公式カレンダー・報道（出典はノートブック 03 と[事業提案書](BUSINESS_PROPOSAL.md)に記載） |

- 乗車時間 1 分未満・24 時間超を除外（**161,778 件、約 2.8%** → 5,535,677 件）
- 5月ファイルに混入していた 4/30 分を除き、**365 日**（2025-05-01〜2026-04-30）の日次テーブルに集計して気象と結合（欠損 0）
- 生データは容量・配布条件の都合でこのリポジトリには含めていません（取得方法は [`data/README.md`](data/README.md)）

## 分析上の注意（限界）

- **対象はシカゴ1都市・1年分**です。東京・大阪など日本の都市にそのまま一般化はできません（特に 35℃超の夏季に気温の非線形効果が出る可能性は未検証）。
- 到着ステーション名が欠損しているトリップが約 **21%**（1,157,898 件）あります。純流量は「出発数 − 到着数」のため、**絶対値ではなく駅間・時間帯間の相対比較**として読むのが適切です。
- 前編（01）では月を数値（1〜12）として線形モデルに入れており、季節性の表現としては単純化しています。気温と学期サイクルが重なる点は、続編 2（03）でキャンパス周辺と市内ほかの比較により分離しました（ただし 1 都市・1 年のため季節との完全な分離ではありません）。
- クラスタ名（ビジネス街集中型など）は時間帯プロファイルと立地からの**解釈**であり、クラスタリング自体が与えたラベルではありません。

### 今後の展望

1. 続編 2 の要因（学期・イベント・天候）を駅×時間帯の需要予測に組み込む（キャンパス周辺駅への学期変数、会員区分別の予測）
2. 夕方ピーク（18 時台）向けの対策と、保存則・トラックの経路・時間を含めた一体最適化（朝・昼・夕方前の 3 ラウンド化までは実施済み）
3. 予測の不確実性（分位点予測）を最適化に直接入れる／過少予測の補正
4. 日本の都市（東京・大阪など）のポート型データへの適用

## リポジトリ構成

```
├── notebooks/
│   ├── 01_divvy_bikeshare_analysis.ipynb         # 前編：要因分析・クラスタリング・偏在分析（Colab 用）
│   ├── 02_demand_forecast_and_rebalancing.ipynb  # 続編：需要予測 → 再配置の最適化
│   └── 03_factor_analysis.ipynb                  # 続編2：要因分析（天候・曜日・学術カレンダー・イベント）
├── src/
│   ├── prepare_data.py                        # 続編用のデータ整形（駅×時間帯の出発/到着、分単位イベント、時間別気象）
│   ├── rebal.py                               # 特徴量・予算つき最適配分
│   ├── prepare_factor_data.py                 # 続編2用のデータ整形（利用者区分・キャンパス周辺・拡張気象）
│   ├── business_case.py                       # 事業提案書の数値（ユニットエコノミクス）の再現
│   └── business_plan_model.py                 # 事業計画の数値（同品質あたりの再配置台数・内製の採算ライン）の再現
├── BUSINESS_PROPOSAL.md                       # 事業提案書
├── BUSINESS_PLAN.md                           # 事業計画と提言
├── images/                                    # ノートブックから書き出した図
├── docs/                                      # GitHub Pages（インタラクティブ地図）と朝の配置プランCSV
├── data/README.md                             # データの取得方法
└── requirements.txt
```

## 再現方法

ノートブックは Google Colab 上（Google Drive マウント）で作成しました。ローカルで実行する場合は、`BASE` のパスを書き換え、Divvy の CSV を `data/raw/` に置いてください。

```bash
pip install -r requirements.txt
jupyter lab notebooks/01_divvy_bikeshare_analysis.ipynb
```

続編（02）は、月次 zip を `data/raw/` に置いてから次を実行し、ノートブックを `notebooks/` から開きます（約 15 分、メモリ 8GB 以上推奨）。

```bash
python src/prepare_data.py data/raw data/ref data/processed
jupyter lab notebooks/02_demand_forecast_and_rebalancing.ipynb
```

続編 2（03）と事業提案書の数値は、次で再現します（Open-Meteo への接続が必要。約 5 分）。

```bash
python src/prepare_factor_data.py data/raw data/processed
jupyter lab notebooks/03_factor_analysis.ipynb
python src/business_case.py data/processed/daily_counts.pkl
```

**使用技術**: Python / pandas / NumPy / SciPy / scikit-learn（LinearRegression, K-means）/ LightGBM / matplotlib / seaborn / folium / Open-Meteo API / Divvy GBFS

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

**Follow-up — from diagnosis to a solution** (`notebooks/02_demand_forecast_and_rebalancing.ipynb`): a LightGBM station×hour demand forecast feeds a budgeted allocation (convex expected-loss per station, solved greedily) and is evaluated by replaying the real trip log of Mar–Apr 2026 (held out). With ~1,000 bike-handlings per day in three rounds (05:00 / 11:00 / 16:00, chosen on a validation month) the simulated lost demand (failed rentals + failed returns) falls by **56%** (from ~242/day) and by 62% at 2,000; a historical-average forecast achieves 48%, a perfect forecast 81%. Gains concentrate in the morning business-district stations (−71%); the 18:00 evening peak improves only modestly (13.6 → 11.1 per day) and remains unsolved. This is a **simulation** under stated assumptions (50% morning reset, current dock capacities from the public GBFS feed, perfect weather forecast, no conservation of bikes between pick-ups and drop-offs, no truck routing, dockless trips excluded).

**Follow-up 2 — factor analysis** (`notebooks/03_factor_analysis.ipynb`): a Poisson GLM with Shapley decomposition explains 94% of daily-trip deviance: temperature/daylight 62%, precipitation/snow 12%, school & university breaks 8%, humidity/cloud 7%, wind 7%, city events 2.5%, weekday 1.5%. The weekday effect looks small overall only because members (weekday) and casual riders (weekend) move in opposite directions. To separate the **academic calendar** from temperature, trips starting within 800 m of a campus are compared with the rest of the city; around UChicago and Northwestern, departures fall by **72% / 80%** during breaks (UIC −40%, winter break only), robust to weather adjustment and to placebo (shifted) schedules. Calendar and event dates were taken only from official calendars/news that could be verified (sources in the notebook). Chicago Marathon day: +59%; Lollapalooza: +19%.

**Business plan & recommendations** ([`BUSINESS_PLAN.md`](BUSINESS_PLAN.md), Japanese): the winning angle is *the same service level with fewer rebalancing moves* — a forecast-driven plan needs 27–38% fewer bike handlings than a historical-average plan for the same reduction in lost trips (simulation), and rebalancing is 30–40% of running costs in Japanese public data (MLIT, 2019 survey; dated). Building in-house (placeholder cost ¥33M/yr) breaks even only at an annual rebalancing spend of ≈¥130M (25% savings) to ≈¥330M (10%); smaller operators should buy or share. It ends with five recommendations, a 90-day plan with Go/No-Go gates, and decisions requested from management.

**Business proposal** ([`BUSINESS_PROPOSAL.md`](BUSINESS_PROPOSAL.md), in Japanese, for port-based micro-mobility operators): with placeholder economics (¥300 fare, 50% recapture), rebalancing pays back only if one bike handling costs ≲ ¥45 (first 250 handlings per day) because only 0.14–0.30 lost trips are recovered per handling at Chicago's low failure rate (1.3%). The proposal therefore recommends measuring the operator's own failure rate first (Phase 0), targeting high-value stations/hours and piggybacking on battery-swap rounds, and reusing the forecasting for staffing/vehicle planning, campus-linked port operations and member/casual-specific demand programs — all to be validated by A/B tests.

Interactive maps (GitHub Pages): station clusters, top-50 OD flows, rebalancing priority, weekday-morning pre-positioning plan — see the links above.

## Data & caveats

- Divvy trips: 5,697,455 rows → 5,535,677 after removing trips < 1 min or > 24 h (2.8%); aggregated to 365 days and 692 stations (≥ 500 trips).
- Weather: Open-Meteo Historical API. Holidays: `holidays` (Illinois).
- Raw data is **not** included; see [`data/README.md`](data/README.md).
- Limitations: single city and a single year; ~21% of trips have no end-station name, so net flow is best read as a *relative* indicator; month is encoded as a number in a linear model; cluster names are interpretations of the profiles.

## Reproduce

Developed on Google Colab. To run locally: `pip install -r requirements.txt`, place the monthly Divvy CSVs in `data/raw/`, set `BASE` in the notebook, and open `notebooks/01_divvy_bikeshare_analysis.ipynb`.

*Built on coursework (Data Handling, final project), reorganized for public sharing.*
