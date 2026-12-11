# Almaty International Airport: the passport-control bottleneck

**DA Project 2, Task 2.** Problem → bottleneck → H1 → H0 → data → test → outcome.
One-page answer: **[memo.pdf](memo.pdf)**. Data sources and limits: **[data_note.pdf](data_note.pdf)**.

## Answer first
| | |
|---|---|
| **Problem** | Long queues on arrival at Almaty airport: multi-hour queues raised by the city akim, "five flights at once, almost an hour at passport control", queue warnings still in 2026 after the new terminal opened (June 2024). |
| **Bottleneck** | Manual passport-control booths in the international arrivals hall, in hours when many flights land. Every international passenger must pass this step; baggage and exit wait for it. |
| **Result** | H0-1 **rejected**: hours with 4+ arrivals wait **+14.7 min** longer (4.3 vs 19.0 min, p < 0.001). H0-2 **rejected**: when open booths are fewer than the schedule needs, 26% of flights wait over 30 min, vs 5% otherwise (p < 0.001). H0-3 **not rejected**: off-schedule flights wait about the same as on-schedule ones (+0.4 min, p = 0.37). |
| **Advice** | Build the booth roster each day from the published arrival schedule (same or fewer booth-hours; move officers from the 07-11h shift to the 01-06h wave). Model estimate: mean wait 14 → 10 min, flights over 30 min cut by half. Then add e-gates. Check it with an A/B test (schedule roster on alternate weeks). |

![wait by hour](figures/wait_by_hour.png)

## Method (7 steps of the brief)
1. **Evidence (3+ public sources):** listed below.
2. **Problem and what I want to find:** In summer 2025, which hours and conditions make international arrivals wait over 30 minutes at passport control, and is it caused by the number of arrivals, by the booth roster, or by flights being off schedule?
3. **Process map:** landing → taxi / bus from remote stand → walk to hall → **passport control (queue)** → baggage reclaim → customs → exit. Queues pile up only at passport control: it is the one step every international passenger passes one by one.
4. **Possible reasons (not overlapping):** R1 demand: too many passengers reach the hall at once (arrival bunching); R2 supply: too few booths open at that moment (roster set by the clock); R3 speed: each passenger takes long (manual checks, low e-gate use); R4 failures: IT / border-system outages. R1 and R2 tested first, plus the airport's own explanation (off-schedule flights).
5. **Hypotheses (written before the tests):**

| # | H1 | H0 (tested) | Test | Data columns |
|---|---|---|---|---|
| 1 | Waiting is longer in hours with 4+ international arrivals | Mean wait is the same in hours with 1-2 and 4+ arrivals | Welch t-test (+ Mann-Whitney check) | `passport_wait_avg_min` by `arrival_load_group` |
| 2 | When booths open < booths the schedule needs, more flights wait > 30 min | The share of flights waiting > 30 min is the same for understaffed and covered hours | Chi-square | `breach_30min` by `understaffed` |
| 3 | Flights 15+ min off schedule wait longer | Mean wait is the same for on- and off-schedule flights | Welch t-test | `passport_wait_avg_min` by `off_schedule` |

6. **Dataset:** simulated on a real base (no public queue data exists for ALA). See [data_note.pdf](data_note.pdf), [simulate_raw.py](simulate_raw.py) (seed 42), [real_anchors.csv](real_anchors.csv).
7. **Test and memo:** [analysis.ipynb](analysis.ipynb) → [memo.pdf](memo.pdf).

## Files
| File | What it is |
|---|---|
| `data_raw.csv` | Raw simulated export, 4,770 rows x 15 cols, dirty on purpose (mixed date formats, RU/EN labels, "mm:ss" text, 4 missing codes, impossible values, duplicates) |
| `data_clean.csv` | Clean data, 4,496 rows x 26 cols: numeric, categorical, datetime and target columns |
| `analysis.ipynb` | Cleaning steps (raw → clean, reproducible) + hypothesis tests + what-if model |
| `data_dictionary.csv` | Name, meaning, type, unit, allowed range, missing-value handling for every column |
| `real_anchors.csv` | Real numbers used to build the simulation, with source URLs and access date |
| `data_note.pdf` | 1 page: where the data comes from, what is in it, what is missing, bias check, what it must not be used for |
| `memo.pdf` | 1 page: problem, bottleneck, H1, H0, result, advice |
| `simulate_raw.py` | Generates `data_raw.csv` (numpy seed 42) |
| `make_docs.py` | Builds the PDFs and the dictionary from `data_clean.csv` |

**Reproduce:** `pip install pandas numpy scipy matplotlib reportlab nbformat nbconvert ipykernel`, then `python simulate_raw.py`, run `analysis.ipynb`, then `python make_docs.py`.

## Cleaning rules (short)
Missing codes ('', n/a, -, NULL) → NaN · exact duplicates dropped · 3 date formats → one datetime · RU/EN/case labels → one English label · "mm:ss" → minutes · e-gate fraction → percent · impossible cells (pax < 1 or > seats, wait < 0 or > 300 min, booths outside 1-20) → NaN, row kept · pax imputed from seats × median load of the aircraft type · booths imputed from the roster of the same hour · KZ citizen share imputed from the region median · **target missing → row dropped, never imputed** · zero waits kept (quiet hours are real) · very long night waits checked and kept (they are the problem itself).

## Data dictionary (`data_clean.csv`)
| Column | Meaning | Type | Unit | Allowed range | Missing values |
|---|---|---|---|---|---|
| `flight_id` | Anonymous flight key | text | - | ALA-00001..ALA-99999, unique | none |
| `sched_arrival` | Scheduled arrival time (local, UTC+5) | datetime | YYYY-MM-DD HH:MM | 2025-06-01..2025-08-31 | none |
| `actual_arrival` | Actual on-block time (local) | datetime | YYYY-MM-DD HH:MM | sched -25 min..+300 min | none |
| `delay_min` | actual - scheduled | numeric | minutes | -25..300 | none |
| `day_of_week` | Day of actual arrival | categorical | - | Monday..Sunday | none |
| `arr_hour` | Clock hour of actual arrival | numeric (int) | hour | 0..23 | none |
| `origin_region` | Region the flight comes from | categorical | - | CIS, Turkey, Middle East, Europe, East Asia, South Asia | none |
| `carrier_type` | Kazakh or foreign airline | categorical | - | KZ carrier, foreign carrier | none |
| `aircraft_type` | Aircraft model | categorical | - | A320, A321, B737, E190, B767, B787, A330 | none |
| `body_type` | Narrow- or wide-body | categorical | - | narrow, wide | none |
| `stand_type` | Contact stand (jet bridge) or remote (bus) | categorical | - | contact, remote, unknown | 'unknown' |
| `seats` | Seats on the aircraft | numeric (int) | seats | 108..290 | none |
| `pax` | Arriving passengers | numeric (int) | passengers | 1..seats | imputed: seats x median load of type |
| `kz_citizen_share` | Share of Kazakh citizens on board | numeric | fraction | 0.05..0.95 | imputed: region median |
| `egate_share` | Passengers who used e-gates | numeric | % of pax | 0..100 | none |
| `manual_pax` | Passengers using manual booths = pax x (1 - egate_share) | numeric | passengers | 0..290 | none |
| `arrivals_same_hour` | International arrivals in the same date-hour | numeric (int) | flights | 1..15 | none |
| `arrival_load_group` | Grouping of arrivals_same_hour (H0-1) | categorical | - | 1-2, 3, 4+ | none |
| `booths_open` | Manual passport booths open (clock roster) | numeric (int) | booths | 1..20 | imputed: roster of same hour |
| `booths_needed` | Booths the schedule needs: manual pax in the hour x 1.4 min / 60, rounded up | numeric (int) | booths | 1..40 | none |
| `booth_gap` | booths_open - booths_needed | numeric (int) | booths | -30..20 | none |
| `understaffed` | booth_gap < 0 (H0-2 group) | categorical | - | yes, no | none |
| `off_schedule` | abs(delay_min) > 15 (H0-3 group) | categorical | - | on, off | none |
| `passport_wait_avg_min` | TARGET: mean wait at passport control for this flight's passengers | numeric | minutes | 0..300 | rows dropped if missing |
| `passport_wait_p90_min` | 90th percentile wait for this flight | numeric | minutes | 0..300 | NaN (descriptive only) |
| `breach_30min` | TARGET (H0-2): 1 if passport_wait_avg_min > 30 | binary | 0/1 | 0, 1 | none |

## Bias check
The data covers only the summer peak (Jun-Aug 2025) and only international arrivals, so waits are higher than a year average would show, and domestic flights, departures, security and baggage are missing. The booth roster, the arrival-hour profile and the e-gate count are my assumptions; if the real roster already follows the schedule, the H0-2 effect would be smaller. IT outages are not modelled, so waiting on outage days is understated. About 3% of rows lost the target and were dropped; here that loss is random, in real logs it may not be (sensors failing in the busiest hours), which would hide the worst queues.

## Sources
1. Airport: a 10-15 min schedule shift puts several flights at passport control at once: [Forbes.kz](https://forbes.kz/news/newsid_197087) (accessed 2026-12-12)
2. City akim raised multi-hour queues; airport explained them: [NUR.KZ](https://www.nur.kz/society/2032733-mnogochasovye-ocheredi-v-aeroportu-almaty-obyasnili-akimu/) (accessed 2026-12-12)
3. Akim Dosaev discussed passenger complaints (queues, baggage over 1 h) with owner TAV: [BES.media](https://bes.media/news/haos-v-aeroportu-almaty-akim-dosaev-obsudil-zhaloby-passazhirov-s-tureckim-vladelcem-2179/) (accessed 2026-12-12)
4. Passengers: 'five flights landed at once', almost 1 h at passport control (pre-2024 terminal): [NUR.KZ](https://www.nur.kz/society/2030222-kakoy-to-koshmar-passazhiry-pozhalovalis-na-ogromnye-ocheredi-v-aeroportu-almaty-video/) (accessed 2026-12-12)
5. New intl terminal (opened June 2024): 20 passport booths + 2 automatic gates: [NUR.KZ](https://www.nur.kz/society/2123478-novyy-terminal-aeroporta-almaty-kak-on-vyglyadit-i-chem-otlichaetsya-ot-starogo-foto/) (accessed 2026-12-12)
6. 23% of passengers used e-gate in the new terminal: [Kapital.kz](https://kapital.kz/gosudarstvo/127098/v-novom-terminale-aeroporta-almaty-23-passazhirov-ispol-zovali-e-gate.html) (accessed 2026-12-12)
7. Queues after a passport-control system failure in the NEW terminal (problem still exists after 2024): [NUR.KZ](https://www.nur.kz/society/2176638-sboy-v-sisteme-na-pasportnom-kontrole-proizoshel-v-aeroportu-almaty/) (accessed 2026-12-12)
8. April 2026: airport warns of possible queues near passport control in peak hours: [BES.media](https://bes.media/news/vozmozhni-ocheredi-v-aeroportu-almati-obratilis-k-passazhiram-21ff75/) (accessed 2026-12-12)
9. Passenger traffic: ~11.9 mln in 2025, 5.76 mln in H1 2026; capacity 14 mln/yr: [The Astana Times](https://astanatimes.com/2026/07/almaty-airports-next-takeoff-can-kazakhstan-build-central-asias-leading-aviation-hub/) (accessed 2026-12-12)
10. Q-Gate cuts passport processing from ~3 min to 50 s (Ministry of Transport): [The Astana Times](https://astanatimes.com/?p=115333) (accessed 2026-12-12)

Problem statement and method: *DA Project 2 brief*; Theory of Constraints: E. Goldratt, *The Goal*.

No personal data: flight IDs are synthetic; no names, phone numbers, IIN or addresses.
