# Data

生データは配布条件・容量の都合でこのリポジトリに含めていません。以下から取得してください。

## Divvy Trip Data

1. <https://divvy-tripdata.s3.amazonaws.com/index.html> を開く
2. `202505-divvy-tripdata.zip` 〜 `202604-divvy-tripdata.zip`（12ヶ月分・合計約 220MB）をダウンロード
3. **notebook 01**：zip を展開して CSV を `data/raw/` に置く（`data/raw/*.csv` を結合します）
4. **notebook 02**：zip のまま `data/raw/` に置き、`python src/prepare_data.py data/raw data/ref data/processed` を実行
5. **notebook 03**：同じ zip を使い、`python src/prepare_factor_data.py data/raw data/processed` を実行（会員区分・自転車種別・キャンパス周辺の日次集計と、拡張気象を取得）
   （注：`202601-divvy-tripdata.zip` の中の CSV 名は `202501-...` と誤記されていますが、中身は 2026 年 1 月分として処理されます）

利用条件は提供元（Lyft Bikes and Scooters, LLC）のデータライセンスに従ってください。

## 気象データ・ステーション定員

- 気象：[Open-Meteo Historical Weather API](https://open-meteo.com) から自動取得します（APIキー不要。notebook 01 は日次、notebook 02・03 は 1 時間値）。
- ステーション定員：Divvy の公開 GBFS フィード（`https://gbfs.lyft.com/gbfs/2.3/chi/en/station_information.json`）を `prepare_data.py` が自動取得します。**取得時点の現在値**で、過去の定員とは異なる可能性があります。

## English

The raw Divvy trip CSVs are not included. Download the 12 monthly files (2025-05 to 2026-04) from the official bucket above and put them in `data/raw/`. Weather data is fetched automatically from Open-Meteo. Follow the data provider's license terms.
