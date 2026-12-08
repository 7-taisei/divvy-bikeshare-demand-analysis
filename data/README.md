# Data

生データは配布条件・容量の都合でこのリポジトリに含めていません。以下から取得してください。

## Divvy Trip Data

1. <https://divvy-tripdata.s3.amazonaws.com/index.html> を開く
2. `202505-divvy-tripdata.zip` 〜 `202604-divvy-tripdata.zip`（12ヶ月分）をダウンロードして展開
3. CSV を `data/raw/` に置く（ノートブックは `data/raw/*.csv` を結合します）

利用条件は提供元（Lyft Bikes and Scooters, LLC）のデータライセンスに従ってください。

## 気象データ

ノートブック内で [Open-Meteo Historical Weather API](https://open-meteo.com) から自動取得します（APIキー不要）。

## English

The raw Divvy trip CSVs are not included. Download the 12 monthly files (2025-05 to 2026-04) from the official bucket above and put them in `data/raw/`. Weather data is fetched automatically from Open-Meteo. Follow the data provider's license terms.
