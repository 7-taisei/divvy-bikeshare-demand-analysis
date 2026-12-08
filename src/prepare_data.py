"""Prepare hourly station-level departure/arrival arrays, trip events and hourly weather for notebook 02.

usage: python src/prepare_data.py ZIP_DIR REF_DIR OUT_DIR
  ZIP_DIR : folder with the 12 monthly Divvy zip files (202505-divvy-tripdata.zip ... 202604-divvy-tripdata.zip)
  REF_DIR : folder for the GBFS station_information.json (downloaded automatically if missing)
  OUT_DIR : output folder (e.g. data/processed)
"""
import sys, zipfile, glob, os, json, io
import numpy as np, pandas as pd, requests

zip_dir, ref_dir, out_dir = sys.argv[1:4]
os.makedirs(out_dir, exist_ok=True)
START, END = pd.Timestamp("2025-05-01"), pd.Timestamp("2026-05-01")
cols = ["ride_id", "rideable_type", "started_at", "ended_at", "start_station_name", "end_station_name"]

frames = []
for z in sorted(glob.glob(os.path.join(zip_dir, "*.zip"))):
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")]
        assert len(names) == 1, (z, names)
        with zf.open(names[0]) as f:
            frames.append(pd.read_csv(f, usecols=cols))
df = pd.concat(frames, ignore_index=True)
print("raw rows", len(df))
df["started_at"] = pd.to_datetime(df["started_at"], format="mixed")
df["ended_at"] = pd.to_datetime(df["ended_at"], format="mixed")
dur = (df["ended_at"] - df["started_at"]).dt.total_seconds() / 60
n0 = len(df)
df = df[(dur >= 1) & (dur <= 1440)]
print("after duration filter", len(df), "removed", n0 - len(df), f"({(n0-len(df))/n0:.2%})")
df = df[(df["started_at"] >= START) & (df["started_at"] < END)].reset_index(drop=True)
print("in period", len(df))

# station universe: >=500 departures (same rule as notebook 01) and present in GBFS capacity table
os.makedirs(ref_dir, exist_ok=True)
gbfs_path = os.path.join(ref_dir, "station_information.json")
if not os.path.exists(gbfs_path):   # public Divvy GBFS feed: current dock capacity per station
    rr = requests.get("https://gbfs.lyft.com/gbfs/2.3/chi/en/station_information.json", timeout=60); rr.raise_for_status()
    open(gbfs_path, "wb").write(rr.content)
gbfs = json.load(open(gbfs_path, encoding="utf-8"))["data"]["stations"]
g = pd.DataFrame(gbfs)[["name", "lat", "lon", "capacity"]].drop_duplicates("name")
cnt = df["start_station_name"].value_counts()
cand = cnt[cnt >= 500].index
stations = g[g["name"].isin(cand)].sort_values("name").reset_index(drop=True)
print("candidate stations (>=500 deps):", len(cand), "matched to GBFS:", len(stations))
sid = {n: i for i, n in enumerate(stations["name"])}
S = len(stations)

df["s_idx"] = df["start_station_name"].map(sid)
df["e_idx"] = df["end_station_name"].map(sid)
T = int((END - START) / pd.Timedelta(hours=1))
df["s_hr"] = ((df["started_at"] - START) // pd.Timedelta(hours=1))
df["e_hr"] = ((df["ended_at"] - START) // pd.Timedelta(hours=1))

dep = np.zeros((S, T), dtype=np.int32)
arr = np.zeros((S, T), dtype=np.int32)
m = df["s_idx"].notna()
np.add.at(dep, (df.loc[m, "s_idx"].astype(int).values, df.loc[m, "s_hr"].astype(int).values), 1)
m = df["e_idx"].notna() & (df["e_hr"] < T)
np.add.at(arr, (df.loc[m, "e_idx"].astype(int).values, df.loc[m, "e_hr"].astype(int).values), 1)
tot_dep_all = df["start_station_name"].notna().sum()
print(f"departures covered by stations in universe: {dep.sum():,} / {tot_dep_all:,} station-start trips ({dep.sum()/tot_dep_all:.1%}); of all trips {dep.sum()/len(df):.1%}")
print(f"arrivals covered: {arr.sum():,} / {df['end_station_name'].notna().sum():,}")

# event table for event-level simulation (minute resolution)
ev_dep = df.loc[df["s_idx"].notna(), ["s_idx", "started_at"]].rename(columns={"s_idx": "st", "started_at": "t"})
ev_dep["kind"] = 0
ev_arr = df.loc[df["e_idx"].notna() & (df["ended_at"] < END), ["e_idx", "ended_at"]].rename(columns={"e_idx": "st", "ended_at": "t"})
ev_arr["kind"] = 1
ev = pd.concat([ev_dep, ev_arr], ignore_index=True)
ev["st"] = ev["st"].astype(np.int32)
ev["min"] = ((ev["t"] - START) // pd.Timedelta(minutes=1)).astype(np.int32)
ev = ev.drop(columns="t").sort_values(["min", "kind"]).reset_index(drop=True)

# hourly weather (Open-Meteo archive)
import time
for attempt in range(4):   # the public API occasionally fails to resolve / times out
    try:
        r = requests.get("https://archive-api.open-meteo.com/v1/archive", params={
            "latitude": 41.85, "longitude": -87.65, "start_date": "2025-05-01", "end_date": "2026-04-30",
            "hourly": "temperature_2m,precipitation,wind_speed_10m", "timezone": "America/Chicago"}, timeout=120)
        r.raise_for_status(); break
    except requests.RequestException as e:
        print("weather request failed:", type(e).__name__, "- retrying"); time.sleep(5 * (attempt + 1))
else:
    raise SystemExit("Open-Meteo request failed repeatedly")
h = r.json()["hourly"]
w = pd.DataFrame({"time": pd.to_datetime(h["time"]), "temp": h["temperature_2m"], "precip": h["precipitation"], "wind": h["wind_speed_10m"]})
assert len(w) == T, (len(w), T)

stations.to_pickle(os.path.join(out_dir, "stations.pkl"))
ev.to_pickle(os.path.join(out_dir, "events.pkl"))
w.to_pickle(os.path.join(out_dir, "weather_hourly.pkl"))
np.savez_compressed(os.path.join(out_dir, "hourly.npz"), dep=dep, arr=arr)
print("saved. S =", S, "T =", T, "events", len(ev))
