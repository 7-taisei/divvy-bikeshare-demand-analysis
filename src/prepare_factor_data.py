"""Data for notebook 03 (factor analysis): daily trips by segment / campus zone + extended daily weather.

usage: python src/prepare_factor_data.py ZIP_DIR OUT_DIR
"""
import sys, zipfile, glob, os, time
import numpy as np, pandas as pd, requests

zip_dir, out_dir = sys.argv[1:3]
os.makedirs(out_dir, exist_ok=True)
START, END = pd.Timestamp("2025-05-01"), pd.Timestamp("2026-05-01")
cols = ["ride_id", "rideable_type", "started_at", "ended_at", "start_lat", "start_lng", "member_casual"]

# approximate campus centre coordinates (public map coordinates) used to define "campus zones"
CAMPUS = {"UChicago": (41.7897, -87.5997), "Northwestern": (42.0565, -87.6753), "UIC": (41.8708, -87.6505),
          "DePaul": (41.9250, -87.6553), "Loyola": (42.0010, -87.6590), "IIT": (41.8348, -87.6270)}
ZONE_KM, CONTROL_KM = 0.8, 3.0

frames = []
for z in sorted(glob.glob(os.path.join(zip_dir, "*.zip"))):
    with zipfile.ZipFile(z) as zf:
        names = [n for n in zf.namelist() if n.lower().endswith(".csv") and not n.startswith("__MACOSX")]
        assert len(names) == 1, (z, names)
        with zf.open(names[0]) as f:
            frames.append(pd.read_csv(f, usecols=cols))
df = pd.concat(frames, ignore_index=True)
df["started_at"] = pd.to_datetime(df["started_at"], format="mixed"); df["ended_at"] = pd.to_datetime(df["ended_at"], format="mixed")
dur = (df["ended_at"] - df["started_at"]).dt.total_seconds() / 60
df = df[(dur >= 1) & (dur <= 1440) & (df["started_at"] >= START) & (df["started_at"] < END)].copy()
df["dur"] = dur[df.index]
print("trips used:", len(df))

def hav(lat, lng, la0, lo0):
    p = np.pi / 180
    a = np.sin((lat - la0) * p / 2) ** 2 + np.cos(lat * p) * np.cos(la0 * p) * np.sin((lng - lo0) * p / 2) ** 2
    return 12742 * np.arcsin(np.sqrt(a))
lat, lng = df["start_lat"].values, df["start_lng"].values
dist = np.stack([hav(lat, lng, *CAMPUS[c]) for c in CAMPUS], axis=1)       # km to each campus
df["zone"] = "other"
for j, c in enumerate(CAMPUS):
    df.loc[dist[:, j] <= ZONE_KM, "zone"] = c
df.loc[(np.nan_to_num(dist, nan=0).min(1) > CONTROL_KM) & ~np.isnan(lat), "zone"] = "control"

df["date"] = df["started_at"].dt.normalize(); df["hour"] = df["started_at"].dt.hour
df["ebike"] = df["rideable_type"].ne("classic_bike")

d = df.groupby("date").agg(trips=("ride_id", "count"), mean_dur=("dur", "mean"))
d["member"] = df[df.member_casual == "member"].groupby("date").size(); d["casual"] = df[df.member_casual == "casual"].groupby("date").size()
d["ebike"] = df[df.ebike].groupby("date").size(); d["classic"] = df[~df.ebike].groupby("date").size()
for z in list(CAMPUS) + ["control", "other"]:
    d[f"zone_{z}"] = df[df.zone == z].groupby("date").size()
d = d.fillna(0).reset_index()
d.to_pickle(os.path.join(out_dir, "daily_counts.pkl"))

# hourly profiles by segment and day type (for business-model insight)
df["wkend"] = df["started_at"].dt.dayofweek >= 5
prof = df.groupby(["member_casual", "wkend", "hour"]).size().rename("trips").reset_index()
prof.to_pickle(os.path.join(out_dir, "hourly_profile_by_segment.pkl"))

# extended weather (Open-Meteo archive): hourly -> daily aggregates, plus daylight
params = {"latitude": 41.85, "longitude": -87.65, "start_date": "2025-05-01", "end_date": "2026-04-30",
          "hourly": "temperature_2m,apparent_temperature,relative_humidity_2m,precipitation,snowfall,cloud_cover,wind_speed_10m,wind_gusts_10m",
          "daily": "daylight_duration,sunshine_duration", "timezone": "America/Chicago"}
for attempt in range(5):
    try:
        r = requests.get("https://archive-api.open-meteo.com/v1/archive", params=params, timeout=120); r.raise_for_status(); break
    except requests.RequestException as e:
        print("weather request failed:", type(e).__name__, "- retrying"); time.sleep(5 * (attempt + 1))
else:
    raise SystemExit("Open-Meteo request failed repeatedly")
j = r.json()
h = pd.DataFrame(j["hourly"]); h["time"] = pd.to_datetime(h["time"]); h["date"] = h["time"].dt.normalize()
w = h.groupby("date").agg(temp=("temperature_2m", "mean"), tmax=("temperature_2m", "max"), tmin=("temperature_2m", "min"),
                          apparent=("apparent_temperature", "mean"), humidity=("relative_humidity_2m", "mean"),
                          precip=("precipitation", "sum"), rain_hours=("precipitation", lambda x: (x >= 0.1).sum()),
                          snow=("snowfall", "sum"), cloud=("cloud_cover", "mean"), wind=("wind_speed_10m", "mean"),
                          gust=("wind_gusts_10m", "max"))
# commuting-hours rain (7-9h and 16-19h local) is what matters for commuters
mask = h["time"].dt.hour.isin([7, 8, 9, 16, 17, 18, 19])
w["precip_commute"] = h[mask].groupby("date")["precipitation"].sum()
dd = pd.DataFrame(j["daily"]); dd["time"] = pd.to_datetime(dd["time"]); dd = dd.set_index("time")
w["daylight_h"] = dd["daylight_duration"] / 3600; w["sunshine_h"] = dd["sunshine_duration"] / 3600
w = w.reset_index()
w.to_pickle(os.path.join(out_dir, "weather_daily_ext.pkl"))
print(d.describe().T[["mean", "min", "max"]].round(1).to_string()); print(w.describe().T[["mean", "min", "max"]].round(2).to_string())
