"""Helper functions: features, forecasting, convex budgeted allocation, event simulation."""
import heapq, math
import numpy as np, pandas as pd
from scipy.stats import norm

START = pd.Timestamp("2025-05-01")


def hourly_index(T):
    return START + pd.to_timedelta(np.arange(T), unit="h")


def build_features(y, weather, hol_dates, stations, cluster, scale):
    """y: (S,T) target counts for one model (dep or arr). Returns long DataFrame (station-major) of features.
    Only information available at the start of day D (i.e. up to D-1 23:59) is used for lag features,
    plus weather (assumed = perfect forecast) and calendar variables."""
    S, T = y.shape
    idx = hourly_index(T)
    yf = y.astype(np.float32)

    def lag(k):
        out = np.full_like(yf, np.nan)
        out[:, k:] = yf[:, :-k]
        return out

    l24, l168, l336, l504, l672 = lag(24), lag(168), lag(336), lag(504), lag(672)
    with np.errstate(all="ignore"):
        roll4 = np.nanmean(np.stack([l168, l336, l504, l672]), axis=0)
    # previous full day total per station (available at midnight)
    n_days = T // 24
    daily = yf.reshape(S, n_days, 24).sum(2)
    prev_day = np.full((S, n_days), np.nan, dtype=np.float32)
    prev_day[:, 1:] = daily[:, :-1]
    prev7 = np.full((S, n_days), np.nan, dtype=np.float32)
    cs = np.cumsum(np.pad(daily, ((0, 0), (1, 0))), axis=1)
    for d in range(7, n_days):
        prev7[:, d] = (cs[:, d] - cs[:, d - 7]) / 7
    prev_day_h = np.repeat(prev_day, 24, axis=1)
    prev7_h = np.repeat(prev7, 24, axis=1)

    hour = idx.hour.values
    dow = idx.dayofweek.values
    is_hol = np.isin(idx.normalize(), hol_dates).astype(np.int8)
    cal = pd.DataFrame({"hour": hour, "dow": dow, "month": idx.month.values, "is_weekend": (dow >= 5).astype(np.int8),
                        "is_holiday": is_hol, "temp": weather["temp"].values, "precip": weather["precip"].values,
                        "wind": weather["wind"].values})
    cal = cal.astype(np.float32)

    def rep(a):  # (T,) -> (S*T,)
        return np.tile(a, S)

    data = {c: rep(cal[c].values) for c in cal.columns}
    data["lag24"] = l24.ravel(); data["lag168"] = l168.ravel(); data["lag336"] = l336.ravel()
    data["roll4w"] = roll4.ravel(); data["prev_day"] = prev_day_h.ravel(); data["prev7_mean"] = prev7_h.ravel()
    data["lat"] = np.repeat(stations["lat"].values.astype(np.float32), T)
    data["lon"] = np.repeat(stations["lon"].values.astype(np.float32), T)
    data["capacity"] = np.repeat(stations["capacity"].values.astype(np.float32), T)
    data["cluster"] = np.repeat(cluster.astype(np.float32), T)
    data["st_scale"] = np.repeat(scale.astype(np.float32), T)
    X = pd.DataFrame(data)
    X["t"] = np.tile(np.arange(T), S)
    X["s"] = np.repeat(np.arange(S), T)
    return X


# ---------- convex budgeted allocation ----------
_SQ2PI = math.sqrt(2 * math.pi)


def _g(d):
    """E[max(0, -(d + eps))] for eps ~ N(0,1) = phi(d) + d * Phi(d)."""
    return math.exp(-0.5 * d * d) / _SQ2PI + d * 0.5 * (1 + math.erf(d / math.sqrt(2)))


def station_loss(x, minF, maxF, sigma, cap, z=0.0):
    """Expected unmet departures + blocked returns over the planning horizon if the station starts it with x bikes.
    Normal approximation of the cumulative net flow: path minimum ~ N(minF, sigma), maximum ~ N(maxF, sigma);
    z shifts both by z*sigma (extra safety buffer)."""
    sg = max(sigma, 1e-6)
    short = sg * _g((x + minF - z * sg) / sg)
    over = sg * _g(-(x + maxF - cap + z * sg) / sg)
    return short + over


def allocate(inv, cap, minF, maxF, sigma, budget, z=0.0):
    """Greedy marginal allocation. The loss is convex and separable across stations, so repeatedly applying the
    single-bike move (+1 or -1 at some station) with the largest loss reduction is optimal for a budget on the total
    number of bikes handled. Returns the post-move inventory."""
    S = len(inv)
    x = [int(v) for v in inv]
    cap = [int(c) for c in cap]
    L = lambda s, v: station_loss(v, minF[s], maxF[s], sigma[s], cap[s], z)
    heap = []

    def push(s):
        l0 = L(s, x[s])
        if x[s] + 1 <= cap[s]:
            heapq.heappush(heap, (-(l0 - L(s, x[s] + 1)), s, 1, x[s]))
        if x[s] - 1 >= 0:
            heapq.heappush(heap, (-(l0 - L(s, x[s] - 1)), s, -1, x[s]))

    for s in range(S):
        push(s)
    used = 0
    while used < budget and heap:
        ng, s, d, xs = heapq.heappop(heap)
        if xs != x[s]:
            continue                     # stale entry (station already moved)
        if -ng <= 1e-9:
            break
        x[s] += d
        used += 1
        push(s)
    return np.array(x, dtype=int)
