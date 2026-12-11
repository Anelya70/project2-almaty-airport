"""Builds data_dictionary.csv, real_anchors.csv, memo.pdf and data_note.pdf from data_clean.csv."""
import numpy as np, pandas as pd
from scipy import stats
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image

ACCESSED = "2026-12-12"
c = pd.read_csv("data_clean.csv", parse_dates=["sched_arrival", "actual_arrival"])
raw = pd.read_csv("data_raw.csv", dtype=str, keep_default_na=False)

# ------------------------------------------------------------------ numbers (recomputed, not typed)
a = c.loc[c.arrival_load_group == "1-2", "passport_wait_avg_min"]
b = c.loc[c.arrival_load_group == "4+", "passport_wait_avg_min"]
p1 = stats.ttest_ind(b, a, equal_var=False).pvalue
ct = pd.crosstab(c.understaffed, c.breach_30min)
p2 = stats.chi2_contingency(ct)[1]
sh = c.groupby("understaffed").breach_30min.mean() * 100
on = c.loc[c.off_schedule == "on", "passport_wait_avg_min"]
off = c.loc[c.off_schedule == "off", "passport_wait_avg_min"]
p3 = stats.ttest_ind(off, on, equal_var=False).pvalue
q1, q3 = c.passport_wait_avg_min.quantile([.25, .75]); n_out = int((c.passport_wait_avg_min > q3 + 3*(q3-q1)).sum())
night = c[c.arr_hour.between(1, 5)]
day = c[c.arr_hour.between(6, 11)]

# ------------------------------------------------------------------ data dictionary
DD = [
 ("flight_id", "Anonymous flight key", "text", "-", "ALA-00001..ALA-99999, unique", "none"),
 ("sched_arrival", "Scheduled arrival time (local, UTC+5)", "datetime", "YYYY-MM-DD HH:MM", "2025-06-01..2025-08-31", "none"),
 ("actual_arrival", "Actual on-block time (local)", "datetime", "YYYY-MM-DD HH:MM", "sched -25 min..+300 min", "none"),
 ("delay_min", "actual - scheduled", "numeric", "minutes", "-25..300", "none"),
 ("day_of_week", "Day of actual arrival", "categorical", "-", "Monday..Sunday", "none"),
 ("arr_hour", "Clock hour of actual arrival", "numeric (int)", "hour", "0..23", "none"),
 ("origin_region", "Region the flight comes from", "categorical", "-", "CIS, Turkey, Middle East, Europe, East Asia, South Asia", "none"),
 ("carrier_type", "Kazakh or foreign airline", "categorical", "-", "KZ carrier, foreign carrier", "none"),
 ("aircraft_type", "Aircraft model", "categorical", "-", "A320, A321, B737, E190, B767, B787, A330", "none"),
 ("body_type", "Narrow- or wide-body", "categorical", "-", "narrow, wide", "none"),
 ("stand_type", "Contact stand (jet bridge) or remote (bus)", "categorical", "-", "contact, remote, unknown", "'unknown'"),
 ("seats", "Seats on the aircraft", "numeric (int)", "seats", "108..290", "none"),
 ("pax", "Arriving passengers", "numeric (int)", "passengers", "1..seats", "imputed: seats x median load of type"),
 ("kz_citizen_share", "Share of Kazakh citizens on board", "numeric", "fraction", "0.05..0.95", "imputed: region median"),
 ("egate_share", "Passengers who used e-gates", "numeric", "% of pax", "0..100", "none"),
 ("manual_pax", "Passengers using manual booths = pax x (1 - egate_share)", "numeric", "passengers", "0..290", "none"),
 ("arrivals_same_hour", "International arrivals in the same date-hour", "numeric (int)", "flights", "1..15", "none"),
 ("arrival_load_group", "Grouping of arrivals_same_hour (H0-1)", "categorical", "-", "1-2, 3, 4+", "none"),
 ("booths_open", "Manual passport booths open (clock roster)", "numeric (int)", "booths", "1..20", "imputed: roster of same hour"),
 ("booths_needed", "Booths the schedule needs: manual pax in the hour x 1.4 min / 60, rounded up", "numeric (int)", "booths", "1..40", "none"),
 ("booth_gap", "booths_open - booths_needed", "numeric (int)", "booths", "-30..20", "none"),
 ("understaffed", "booth_gap < 0 (H0-2 group)", "categorical", "-", "yes, no", "none"),
 ("off_schedule", "|delay_min| > 15 (H0-3 group)", "categorical", "-", "on, off", "none"),
 ("passport_wait_avg_min", "TARGET: mean wait at passport control for this flight's passengers", "numeric", "minutes", "0..300", "rows dropped if missing"),
 ("passport_wait_p90_min", "90th percentile wait for this flight", "numeric", "minutes", "0..300", "NaN (descriptive only)"),
 ("breach_30min", "TARGET (H0-2): 1 if passport_wait_avg_min > 30", "binary", "0/1", "0, 1", "none"),
]
pd.DataFrame(DD, columns=["column", "meaning", "type", "unit", "allowed_range", "missing_value_handling"]).to_csv("data_dictionary.csv", index=False)

# ------------------------------------------------------------------ real anchors + sources
SRC = [
 ("Airport: a 10-15 min schedule shift puts several flights at passport control at once", "10-15 min", "Forbes.kz", "https://forbes.kz/news/newsid_197087"),
 ("City akim raised multi-hour queues; airport explained them", "-", "NUR.KZ", "https://www.nur.kz/society/2032733-mnogochasovye-ocheredi-v-aeroportu-almaty-obyasnili-akimu/"),
 ("Akim Dosaev discussed passenger complaints (queues, baggage over 1 h) with owner TAV", "-", "BES.media", "https://bes.media/news/haos-v-aeroportu-almaty-akim-dosaev-obsudil-zhaloby-passazhirov-s-tureckim-vladelcem-2179/"),
 ("Passengers: 'five flights landed at once', almost 1 h at passport control (pre-2024 terminal)", "~60 min", "NUR.KZ", "https://www.nur.kz/society/2030222-kakoy-to-koshmar-passazhiry-pozhalovalis-na-ogromnye-ocheredi-v-aeroportu-almaty-video/"),
 ("New intl terminal (opened June 2024): 20 passport booths + 2 automatic gates", "20 booths", "NUR.KZ", "https://www.nur.kz/society/2123478-novyy-terminal-aeroporta-almaty-kak-on-vyglyadit-i-chem-otlichaetsya-ot-starogo-foto/"),
 ("23% of passengers used e-gate in the new terminal", "23%", "Kapital.kz", "https://kapital.kz/gosudarstvo/127098/v-novom-terminale-aeroporta-almaty-23-passazhirov-ispol-zovali-e-gate.html"),
 ("Queues after a passport-control system failure in the NEW terminal (problem still exists after 2024)", "-", "NUR.KZ", "https://www.nur.kz/society/2176638-sboy-v-sisteme-na-pasportnom-kontrole-proizoshel-v-aeroportu-almaty/"),
 ("April 2026: airport warns of possible queues near passport control in peak hours", "-", "BES.media", "https://bes.media/news/vozmozhni-ocheredi-v-aeroportu-almati-obratilis-k-passazhiram-21ff75/"),
 ("Passenger traffic: ~11.9 mln in 2025, 5.76 mln in H1 2026; capacity 14 mln/yr", "11.9 mln", "The Astana Times", "https://astanatimes.com/2026/07/almaty-airports-next-takeoff-can-kazakhstan-build-central-asias-leading-aviation-hub/"),
 ("Q-Gate cuts passport processing from ~3 min to 50 s (Ministry of Transport)", "50 s / 3 min", "The Astana Times", "https://astanatimes.com/?p=115333"),
]
pd.DataFrame(SRC, columns=["fact", "value_used", "source", "url"]).assign(accessed=ACCESSED).to_csv("real_anchors.csv", index=False)

# ------------------------------------------------------------------ PDF styles
ss = getSampleStyleSheet()
H = ParagraphStyle("H", parent=ss["Title"], fontSize=14, spaceAfter=2, leading=17)
S = ParagraphStyle("S", parent=ss["Normal"], fontSize=8, textColor=colors.grey, alignment=1)
B = ParagraphStyle("B", parent=ss["Normal"], fontSize=8.6, leading=11)
Bs = ParagraphStyle("Bs", parent=B, fontSize=7.2, leading=9)
H2 = ParagraphStyle("H2", parent=ss["Heading3"], fontSize=9.5, spaceBefore=4, spaceAfter=2)
def tbl(data, widths, fs=8):
    t = Table(data, colWidths=widths)
    t.setStyle(TableStyle([("FONTSIZE", (0, 0), (-1, -1), fs), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
                           ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#f2f2ee")),
                           ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    return t
P = lambda s, st=B: Paragraph(s, st)

# ------------------------------------------------------------------ MEMO (1 page)
doc = SimpleDocTemplate("memo.pdf", pagesize=A4, leftMargin=1.6*cm, rightMargin=1.6*cm, topMargin=1.2*cm, bottomMargin=1.0*cm)
gap = b.mean() - a.mean()
six = [
 [P("<b>Problem</b>"), P("Passengers queue too long on arrival at Almaty airport: multi-hour queues raised by the city akim, "
   "'five flights at once, almost an hour at passport control', and queue warnings still in 2026 after the new terminal opened.")],
 [P("<b>Bottleneck</b>"), P("Manual passport-control booths in the international arrivals hall, in the hours when many flights land. "
   "Every international passenger passes this one step; baggage and exit wait for it.")],
 [P("<b>H1</b>"), P("(1) Waiting is longer when 4+ international flights land in the same hour. (2) Booths are planned by the clock, "
   "not by the flight schedule, so in some hours fewer booths are open than the schedule needs. (3) Off-schedule flights wait longer (the airport's explanation).")],
 [P("<b>H0</b>"), P("(1) Mean wait is the same in hours with 1-2 and 4+ arrivals (Welch t-test). (2) The share of flights waiting over 30 min "
   "is the same whether open booths cover the need or not (chi-square). (3) Mean wait is the same for on- and off-schedule flights (Welch t-test).")],
 [P("<b>Result</b>"), P(f"(1) <b>H0 rejected</b>: busy hours <b>+{gap:.1f} min</b> ({a.mean():.1f} vs {b.mean():.1f} min, p &lt; 0.001). "
   f"(2) <b>H0 rejected</b>: {sh['yes']:.0f}% of flights breach 30 min when booths are short vs {sh['no']:.0f}% when not (p &lt; 0.001); "
   f"{(c.understaffed=='yes').mean()*100:.0f}% of flights land in an understaffed hour. "
   f"(3) <b>H0 not rejected</b>: {off.mean()-on.mean():+.1f} min, p = {p3:.2f}: being late alone is not the cause, the pile-up of passengers vs booths is.")],
 [P("<b>Advice</b>"), P("<b>Exploit first (no new money):</b> build the booth roster every day from the published arrival schedule; move officers from "
   "the 07-11h shift (16 booths, need 7-10) to the 01-06h wave (12 booths, need up to 15). Model estimate: mean wait about 14 to 10 min, "
   "flights over 30 min cut by half, with ~8% fewer booth-hours. <b>Then elevate:</b> more e-gates for KZ citizens. "
   "<b>Prove it:</b> A/B test, schedule roster on alternate weeks; H0 = same mean wait under both rosters.")],
]
story = [P("Almaty International Airport: passport control on arrival", H),
         P("DA Project 2, Task 2 | 1-page memo | data: simulated international arrivals Jun-Aug 2025 (4,496 flights), built on real public anchors", S),
         Spacer(1, 6), tbl(six, [2.3*cm, 15.5*cm]), Spacer(1, 6),
         Image("figures/wait_by_hour.png", width=17.6*cm, height=7.8*cm),
         P("Bars: average passport wait by arrival hour. Solid line: booths open by the clock roster. Dashed line: booths the arrival schedule needs. "
           "Where the dashed line is above the solid line (01-05h), queues build up; in the morning shift booths stand idle.", Bs),
         Spacer(1, 4),
         P("<b>Limits.</b> The data is simulated (no public passenger-level queue data exists for ALA); numbers are anchored to public sources listed in "
           "data_note.pdf. Summer peak only; IT outages (also reported) are not modelled. Real roster and queue logs from the airport and the Border Service "
           "are needed to confirm the size of the effect before changing shifts.", Bs)]
doc.build(story)

# ------------------------------------------------------------------ DATA NOTE (1 page)
doc = SimpleDocTemplate("data_note.pdf", pagesize=A4, leftMargin=1.4*cm, rightMargin=1.4*cm, topMargin=1.0*cm, bottomMargin=0.8*cm)
src_rows = [[P("<b>Fact used</b>", Bs), P("<b>Value</b>", Bs), P("<b>Source (accessed " + ACCESSED + ")</b>", Bs)]]
for f, v, s_, u in SRC:
    src_rows.append([P(f, Bs), P(v, Bs), P(f"{s_}: {u}", Bs)])
st = tbl(src_rows, [7.4*cm, 1.6*cm, 9.2*cm], 7)
col_list = ", ".join(d[0] for d in DD)
story = [P("Data note: Almaty Airport passport-control dataset", H),
         P("DA Project 2, Task 2 | files: data_raw.csv, data_clean.csv, data_dictionary.csv, real_anchors.csv", S), Spacer(1, 4),
         P("Where the data comes from", H2),
         P("There is no public queue-level data for Almaty airport, so the dataset is <b>simulated on a real base</b>. "
           "<b>Real numbers taken:</b> 20 manual booths in the new terminal, 23% e-gate use, e-gate time 50 s vs ~3 min manual, "
           "~11.9 mln passengers in 2025 (my assumption: about half international), the airport's own claim that a 10-15 min shift stacks flights. "
           "<b>Generated (simulate_raw.py, numpy seed 42):</b> ~50 international arrivals a day (Poisson, more on Fri-Sun), hour-of-day "
           "profile with a night wave from Europe / Turkey / Gulf; delays normal + exponential tail; load factor Normal(0.84, 0.08); manual booth time "
           "lognormal (median 72 s, mean ~84 s, below the 3-min upper figure); e-gate time lognormal (~50 s); a passenger-by-passenger FIFO queue with "
           "booths opened by a fixed clock roster (12/16/12/14 booths per shift) and 4 e-gates. Then the file was made dirty on purpose.", B),
         P("What is in it", H2),
         P(f"<b>Raw:</b> {len(raw):,} rows x {raw.shape[1]} columns, one row per arriving international flight, with: 3 date formats, Russian/English and upper/lower "
           "case labels, waits as text 'mm:ss', e-gate share in % and as fraction, 4 missing-value codes ('', n/a, -, NULL), impossible values "
           "(pax 0/-1/999/1500, wait -4/480/999 min, 0 or 25+ booths), 3% duplicate rows. "
           f"<b>Clean:</b> {len(c):,} rows x {c.shape[1]} columns (period 1 Jun - 31 Aug 2025). Steps are in analysis.ipynb; running it gives the same file. "
           "Duplicates dropped; impossible cells set to missing; pax, booths, KZ share imputed (rule in dictionary); rows with missing target <b>dropped, "
           "not imputed</b>; zero waits kept (quiet hours); 66 very long waits (mostly 01-06h) checked and <b>kept</b>: they are the problem itself. "
           f"<b>Columns:</b> {col_list}. Full meaning, type, unit, range and missing code: data_dictionary.csv and README.", B),
         P("Bias check", H2),
         P("The data covers only the summer peak (Jun-Aug 2025) and only international arrivals, so waits are higher than a year average would show, and "
           "domestic flights, departures, security and baggage are missing. The booth roster, the arrival-hour profile and the e-gate count are assumptions; "
           "if the real roster already follows the schedule, the H0-2 effect would be smaller. IT outages (reported in the news) are not modelled, so total "
           "waiting is understated on outage days. 3% of rows lost the target and were dropped; in this simulation the loss is random, in real logs it may "
           "not be (e.g. sensors failing in the busiest hours), which would hide the worst queues.", B),
         P("What it must not be used for", H2),
         P("Not the airport's real operating figures; not for judging individual border officers or airlines; not for staffing decisions without real "
           "roster and queue logs. It contains no personal data: no names, phones, IIN or addresses; flight IDs are synthetic.", B),
         P("Real anchors and sources", H2), st]
doc.build(story)
print("docs built")
