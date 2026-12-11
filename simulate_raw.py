"""
simulate_raw.py - builds data_raw.csv for Project 2 (Almaty International Airport).

What it does
------------
1. Builds a summer-2025 schedule of INTERNATIONAL ARRIVALS at Almaty (ALA), 1 Jun - 31 Aug 2025.
2. Adds real-life noise: delays / early arrivals (the airport says a 10-15 min shift
   is enough to put several flights at passport control at once).
3. Turns every flight into passengers who walk to the arrival passport hall.
4. Runs a passenger-by-passenger queue simulation of passport control:
   - manual booths: the number open is set by a CLOCK roster (fixed per hour of day),
     max 20 booths (new international terminal, NUR.KZ, 2024);
   - e-gates for eligible Kazakh citizens (23% used e-gates in the first days, Kapital.kz).
5. Writes one row per flight, then makes the file "dirty" on purpose (mixed formats,
   duplicates, missing codes, impossible values), the way a real export looks.

Every real anchor used is listed in REAL_ANCHORS below and in data_note.pdf.
Run:  python simulate_raw.py      (same seed -> same file)
"""
import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)

# ---------------------------------------------------------------- real anchors
REAL_ANCHORS = {
    "annual_pax_2025": 11.93e6,          # Astana Times 2026 / Interfax: ~11.9-12 mln passengers in 2025
    "intl_share_of_pax": 0.50,           # assumption: about half of ALA traffic is international
    "manual_booths_max": 20,             # NUR.KZ, new international terminal: 20 passport booths
    "egate_use_share": 0.23,             # Kapital.kz: 23% of passengers used e-gate in the new terminal
    "egate_service_s": 50,               # Ministry of Transport (Astana Times): Q-Gate 50 s vs ~3 min manual
    "manual_service_s_upper": 180,       # same source: manual check "about 3 minutes"
    "bunching_shift_min": (10, 15),      # Forbes.kz: a 10-15 min schedule shift stacks several flights
}

START, END = pd.Timestamp("2025-06-01"), pd.Timestamp("2025-08-31 23:59")
DAYS = pd.date_range(START.normalize(), END.normalize(), freq="D")

# International arrivals: ~3 mln arriving intl pax/yr -> ~8,200/day in an average month,
# summer is ~15% above average -> ~9,400/day; ~160 pax per flight -> ~55-60 flights/day.
# Hour-of-day profile of scheduled international arrivals at ALA (night/early-morning
# wave from Europe, Turkey, Gulf; evening wave from Asia and CIS). Shape is an assumption.
HOUR_WEIGHTS = np.array([
    4, 5, 6, 7, 7, 6, 4, 3, 2, 2, 2, 2,   # 00-11
    2, 2, 3, 3, 3, 3, 4, 4, 5, 5, 5, 4    # 12-23
], dtype=float)
HOUR_WEIGHTS /= HOUR_WEIGHTS.sum()

ORIGINS = {   # region: (share of flights, mean delay min, sd delay, wide-body share, share KZ citizens)
    "CIS":              (0.34, 8, 22, 0.02, 0.55),
    "Turkey":           (0.18, 14, 28, 0.15, 0.45),
    "Middle East":      (0.16, 12, 26, 0.30, 0.40),
    "Europe":           (0.12, 15, 30, 0.45, 0.50),
    "East Asia":        (0.12, 10, 24, 0.25, 0.30),
    "South Asia":       (0.08, 16, 32, 0.20, 0.25),
}
AIRCRAFT = {  # type: (seats, body)
    "A320": (180, "narrow"), "A321": (212, "narrow"), "B737": (189, "narrow"),
    "E190": (108, "narrow"), "B767": (250, "wide"), "B787": (290, "wide"),
    "A330": (290, "wide"),
}
NARROW = ["A320", "A321", "B737", "E190"]
NARROW_P = [0.38, 0.32, 0.22, 0.08]
WIDE = ["B767", "B787", "A330"]
WIDE_P = [0.35, 0.40, 0.25]

# Clock roster of OPEN manual booths by hour of day (fixed shift plan, NOT linked to the schedule).
ROSTER = np.array([
    12, 12, 12, 12, 12, 12,   # 00-05 night shift
    16, 16, 16, 16, 16, 16,   # 06-11 day shift A
    12, 12, 12, 12, 12, 12,   # 12-17 day shift B
    14, 14, 14, 14, 12, 12,   # 18-23 evening shift
])
EGATES = 4                    # assumption between 2 (opening, NUR.KZ) and 8 (bes.media, Dec 2026)

# ---------------------------------------------------------------- 1. schedule
rows = []
fid = 0
for day in DAYS:
    weekday = day.dayofweek
    n_flights = rng.poisson(53 if weekday in (4, 5, 6) else 49)   # more on Fri-Sun
    hours = rng.choice(24, size=n_flights, p=HOUR_WEIGHTS)
    for h in hours:
        fid += 1
        minute = int(rng.choice(np.arange(0, 60, 5)))           # schedules are set on 5-minute slots
        sched = day + pd.Timedelta(hours=int(h), minutes=minute)
        region = rng.choice(list(ORIGINS), p=[v[0] for v in ORIGINS.values()])
        _, mu_d, sd_d, wide_share, kz_share = ORIGINS[region]
        wide = rng.random() < wide_share
        ac = rng.choice(WIDE, p=WIDE_P) if wide else rng.choice(NARROW, p=NARROW_P)
        seats = AIRCRAFT[ac][0]
        load = float(np.clip(rng.normal(0.84, 0.08), 0.45, 1.0))  # load factor
        pax = int(round(seats * load))
        # delay: mostly near schedule, long right tail, some early arrivals
        delay = rng.normal(mu_d - 8, sd_d * 0.5) if rng.random() < 0.8 else rng.exponential(45)
        delay = float(np.clip(delay, -25, 300))
        actual = sched + pd.Timedelta(minutes=round(delay))
        carrier = "KZ carrier" if rng.random() < 0.55 else "foreign carrier"
        kz_cit = float(np.clip(rng.normal(kz_share, 0.08), 0.05, 0.95))
        rows.append(dict(flight_id=f"ALA-{fid:05d}", sched_arrival=sched, actual_arrival=actual,
                         origin_region=region, carrier_type=carrier, aircraft_type=ac,
                         body_type=AIRCRAFT[ac][1], seats=seats, pax=pax,
                         kz_citizen_share=kz_cit))
fl = pd.DataFrame(rows).sort_values("actual_arrival").reset_index(drop=True)

# ---------------------------------------------------------------- 2. passengers
# time from on-block to passport hall: taxi-in + deplane + walk (remote stands take longer)
p_rows = []
for i, f in fl.iterrows():
    remote = rng.random() < (0.35 if f.body_type == "narrow" else 0.15)  # bus from remote stand
    fl.loc[i, "stand_type"] = "remote" if remote else "contact"
    base = f.actual_arrival + pd.Timedelta(minutes=float(rng.normal(9, 2)) + (8 if remote else 0))
    # passengers leave the aircraft over ~10-20 min (buses come in batches)
    spread = 18 if remote else 12
    offs = np.sort(rng.uniform(0, spread, f.pax))
    # e-gate use: only KZ citizens with biometric passports; overall ~23% of all passengers
    egate_p = min(0.95, REAL_ANCHORS["egate_use_share"] / 0.47 * f.kz_citizen_share)
    use_eg = rng.random(f.pax) < egate_p
    for o, eg in zip(offs, use_eg):
        p_rows.append((base + pd.Timedelta(minutes=float(o)), i, bool(eg)))

pax = pd.DataFrame(p_rows, columns=["t_hall", "flight_idx", "egate"]).sort_values("t_hall")
t0 = START.normalize()
pax["t"] = (pax.t_hall - t0).dt.total_seconds() / 60.0   # minutes since start

# ---------------------------------------------------------------- 3. queue simulation
def booths_open(tmin):
    hour = int((tmin // 60) % 24)
    return ROSTER[hour]

def simulate(queue_df, servers_fn, service_sampler):
    """FIFO multi-server queue where the number of open servers can change every hour.
    Returns waiting minutes per passenger (same order as queue_df)."""
    waits = np.empty(len(queue_df))
    free_at = []                      # heap of (time server becomes free, server id)
    max_srv = 20
    srv_free = np.zeros(max_srv)      # next free time per server
    for k, t in enumerate(queue_df.t.values):
        n_open = servers_fn(t)
        # earliest free among the servers that are open at time t
        cand = srv_free[:n_open]
        j = int(np.argmin(cand))
        start = max(t, cand[j])
        # if the start falls in another hour with fewer booths, the queue keeps the
        # server it got (a booth officer finishes the passenger) - simple approximation
        dur = service_sampler()
        srv_free[j] = start + dur
        waits[k] = start - t
    return waits

def manual_service():
    # lognormal, mean ~84 s, long tail (visas, questions); capped at 10 min
    return min(rng.lognormal(np.log(72), 0.55), 600) / 60.0

def egate_service():
    return min(rng.lognormal(np.log(REAL_ANCHORS["egate_service_s"] - 5), 0.35), 240) / 60.0

man = pax[~pax.egate].copy()
eg = pax[pax.egate].copy()
man["wait"] = simulate(man, booths_open, manual_service)
eg["wait"] = simulate(eg, lambda t: EGATES, egate_service)
allp = pd.concat([man, eg])

agg = allp.groupby("flight_idx").agg(
    passport_wait_avg_min=("wait", "mean"),
    passport_wait_p90_min=("wait", lambda w: np.percentile(w, 90)),
    egate_share=("egate", "mean"),
    first_pax_at_hall=("t_hall", "min"),
)
fl = fl.join(agg)
fl["booths_open"] = [ROSTER[t.hour] for t in fl.first_pax_at_hall]

# ---------------------------------------------------------------- 4. make it dirty
raw = fl.copy()
raw["passport_wait_avg_min"] = raw.passport_wait_avg_min.round(1)
raw["passport_wait_p90_min"] = raw.passport_wait_p90_min.round(1)
raw["egate_share"] = (raw.egate_share * 100).round(0)             # percent in raw
raw["kz_citizen_share"] = raw.kz_citizen_share.round(2)
raw = raw.drop(columns=["first_pax_at_hall"])
n = len(raw)

def pick(frac):
    return rng.choice(n, size=int(n * frac), replace=False)

# mixed date formats in sched_arrival and actual_arrival
fmt_a = "%Y-%m-%d %H:%M"
fmt_b = "%d.%m.%Y %H:%M"
fmt_c = "%m/%d/%Y %I:%M %p"
raw["sched_arrival"] = raw.sched_arrival.dt.strftime(fmt_a)
raw["actual_arrival"] = raw.actual_arrival.dt.strftime(fmt_a)
for idx in pick(0.20):
    raw.loc[idx, "actual_arrival"] = pd.Timestamp(raw.loc[idx, "actual_arrival"]).strftime(fmt_b)
for idx in pick(0.08):
    raw.loc[idx, "sched_arrival"] = pd.Timestamp(raw.loc[idx, "sched_arrival"]).strftime(fmt_c)

# category spelling chaos (Russian / English / case)
ru_region = {"CIS": "СНГ", "Turkey": "Турция", "Middle East": "Ближний Восток",
             "Europe": "Европа", "East Asia": "Вост. Азия", "South Asia": "Южная Азия"}
for idx in pick(0.12):
    raw.loc[idx, "origin_region"] = ru_region[raw.loc[idx, "origin_region"]]
for idx in pick(0.06):
    raw.loc[idx, "origin_region"] = raw.loc[idx, "origin_region"].upper() + " "
for idx in pick(0.10):
    raw.loc[idx, "carrier_type"] = {"KZ carrier": "kz", "foreign carrier": "Foreign"}[raw.loc[idx, "carrier_type"]]
for idx in pick(0.07):
    raw.loc[idx, "aircraft_type"] = raw.loc[idx, "aircraft_type"].lower().replace("a3", "a-3")
raw["stand_type"] = raw.stand_type.astype(object)
for idx in pick(0.05):
    raw.loc[idx, "stand_type"] = {"remote": "Удалённая", "contact": "Телетрап"}[raw.loc[idx, "stand_type"]]

# wait sometimes exported as "mm:ss" text
raw["passport_wait_avg_min"] = raw.passport_wait_avg_min.astype(object)
for idx in pick(0.06):
    v = float(raw.loc[idx, "passport_wait_avg_min"])
    raw.loc[idx, "passport_wait_avg_min"] = f"{int(v)}:{int(round((v % 1) * 60)):02d}"

# egate share sometimes as fraction instead of percent
raw["egate_share"] = raw.egate_share.astype(object)
for idx in pick(0.08):
    raw.loc[idx, "egate_share"] = round(float(raw.loc[idx, "egate_share"]) / 100, 2)

# missing values with different codes
for col, frac in [("pax", 0.03), ("passport_wait_avg_min", 0.025), ("booths_open", 0.02),
                  ("kz_citizen_share", 0.03), ("stand_type", 0.02), ("passport_wait_p90_min", 0.02)]:
    raw[col] = raw[col].astype(object)
    for idx in pick(frac):
        raw.loc[idx, col] = rng.choice(["", "n/a", "-", "NULL"])

# impossible values (sensor / typing errors)
raw["pax"] = raw.pax.astype(object)
for idx in pick(0.006):
    raw.loc[idx, "pax"] = int(rng.choice([0, 999, -1, 1500]))
for idx in pick(0.005):
    raw.loc[idx, "passport_wait_avg_min"] = float(rng.choice([-4.0, -1.0, 480.0, 999.0]))
for idx in pick(0.004):
    raw.loc[idx, "booths_open"] = int(rng.choice([0, 25, 40]))

# duplicates (same flight exported twice by two systems)
dups = raw.iloc[pick(0.03)]
raw = pd.concat([raw, dups]).sample(frac=1, random_state=SEED).reset_index(drop=True)

raw.to_csv("data_raw.csv", index=False)
print("rows:", len(raw), "cols:", raw.shape[1])
