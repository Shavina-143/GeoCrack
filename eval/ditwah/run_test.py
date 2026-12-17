"""Step 3 of the Cyclone Ditwah test: would a simple rain-forecast rule have flagged divisions before
NBRO's red (Level 3) landslide warning, and how often does it flag places that never went red?

Rule (fixed before looking at the results): flag a DS division when the forecast rain for any
24-hour window reaches the line (NBRO's 75 / 100 / 150 mm; 100 mm is the headline).

Only forecasts made in advance are used. Open-Meteo's `previous_day1` value for an hour was forecast
about 24 hours before that hour, so the forecast for a whole 24-hour window starting at t was complete
by t - 1 h; we add 6 hours for publishing delay and count the flag at t + 5 h. (`--day2` uses the
forecasts made 48 hours ahead: flag at t - 19 h.)

Reads divisions.csv and forecasts.csv (and forecasts_2025.csv if present); writes results.md and
chart.png. Needs pandas (matplotlib for the chart).
    python -m eval.ditwah.run_test
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
SL = pd.Timedelta(hours=5, minutes=30)          # Sri Lanka time = UTC + 5:30
STORM = (pd.Timestamp("2025-11-20"), pd.Timestamp("2025-12-06"))   # UTC, the storm and the days around it
LINES = [75, 100, 150]
HEADLINE = 100


def load(day: str):
    div = pd.read_csv(HERE / "divisions.csv")
    for c in ("first_l2", "first_red"):
        div[c] = pd.to_datetime(div[c]) - SL                     # Sri Lanka time -> UTC
    fc = pd.read_csv(HERE / "forecasts.csv", parse_dates=["hour_utc"])
    col = f"{day}_mm"
    lag = pd.Timedelta(hours=5) if day == "day1" else pd.Timedelta(hours=-19)
    msgs = pd.to_datetime(pd.read_csv(HERE / "message_times.csv")["issued"]) - SL
    return div, fc, col, lag, msgs.sort_values().tolist()


def flag_times(fc: pd.DataFrame, col: str, lag: pd.Timedelta, line: float) -> dict:
    """First time each division would have been flagged inside the storm window."""
    out = {}
    for (district, ds), g in fc.groupby(["district", "ds"]):
        s = g.set_index("hour_utc")[col].astype(float).fillna(0).sort_index()
        ahead = s[::-1].rolling(24, min_periods=24).sum()[::-1]            # rain in [t, t + 24 h)
        hit = ahead[(ahead >= line) & (ahead.index >= STORM[0]) & (ahead.index < STORM[1])]
        out[(district, ds)] = hit.index[0] + lag if len(hit) else pd.NaT
    return out


def hours(td) -> float:
    return td / pd.Timedelta(hours=1)


def main() -> None:
    day = "day2" if "--day2" in sys.argv else "day1"
    div, fc, col, lag, msgs = load(day)
    red = div[div["max_level"] == 3].copy()
    other = div[div["max_level"] < 3].copy()
    lines = [f"# Cyclone Ditwah test: rain forecasts vs NBRO's red warnings", "",
             f"Forecasts made {'one day' if day == 'day1' else 'two days'} ahead (Open-Meteo Previous Runs API), "
             f"plus 6 hours for publishing. NBRO messages from the `ditwahLandslide` dataset (DMC reports). "
             f"Divisions: {len(div)} ({len(red)} reached red, {len(other)} did not).", ""]
    summary = {}
    for line in LINES:
        ft = flag_times(fc, col, lag, line)
        red["flag"] = [ft.get((a, b), pd.NaT) for a, b in zip(red["district"], red["ds"])]
        red["lead_h"] = [hours(r - f) if pd.notna(f) else None for r, f in zip(red["first_red"], red["flag"])]
        # worst case for missing messages: red came right after the last recorded message before it
        prev = [max([m for m in msgs if m < r], default=r) for r in red["first_red"]]
        red["lead_worst_h"] = [hours(p - f) if pd.notna(f) else None for p, f in zip(prev, red["flag"])]
        red["lead_l2_h"] = [hours(r - f) if pd.notna(f) and pd.notna(r) else None for r, f in zip(red["first_l2"], red["flag"])]
        before = red[red["lead_h"].fillna(-1) > 0]
        in48 = before[before["lead_h"] <= 48]
        early = before[before["lead_h"] > 48]
        never = red[red["flag"].isna()]
        after = red[(red["lead_h"].notna()) & (red["lead_h"] <= 0)]
        oth_flag = [(a, b) for a, b in zip(other["district"], other["ds"]) if pd.notna(ft.get((a, b), pd.NaT))]
        named = other[other["nbro_listed"] == 1]
        named_flag = [k for k in oth_flag if k in set(zip(named["district"], named["ds"]))]
        summary[line] = dict(before=len(before), in48=len(in48), early=len(early), after=len(after), never=len(never),
                             med=before["lead_h"].median(), med_worst=red.loc[red["lead_worst_h"].fillna(-1) > 0, "lead_worst_h"].median(),
                             worst_before=int((red["lead_worst_h"].fillna(-1) > 0).sum()),
                             l2_before=int((red["lead_l2_h"].fillna(-1) > 0).sum()),
                             other_flag=len(oth_flag), named_flag=len(named_flag), named=len(named))
        if line == HEADLINE:
            other_fl = other.assign(f=[ft.get((a, b), pd.NaT) for a, b in zip(other["district"], other["ds"])])
            by_level = {lv: (int(g["f"].notna().sum()), len(g)) for lv, g in other_fl.groupby("max_level")}
            chart_other = other_fl["f"].dropna().sort_values()
            detail = red.sort_values("first_red")[["district", "ds", "first_red", "flag", "lead_h", "lead_worst_h"]]
            chart_red, chart_flag = red["first_red"].sort_values(), red["flag"].dropna().sort_values()
    lines += ["## Results", "",
              f"| Line (mm in 24 h) | Red divisions flagged before red | within 48 h before | more than 48 h before | "
              f"flagged only after red | never flagged | middle lead time (h) | worst case: flagged before | worst case middle (h) | "
              f"before first Level 2+ | did NOT go red but flagged |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    n = len(red)
    for line in LINES:
        s = summary[line]
        lines.append(f"| {line} | {s['before']} of {n} | {s['in48']} | {s['early']} | {s['after']} | {s['never']} | "
                     f"{s['med']:.0f} | {s['worst_before']} of {n} | {s['med_worst']:.0f} | {s['l2_before']} of {n} | "
                     f"{s['other_flag']} of {len(other)} ({s['named_flag']} of {s['named']} named by NBRO) |")
    s = summary[HEADLINE]
    names = {0: "NBRO never named the division", 1: "highest NBRO level was 1", 2: "highest NBRO level was 2"}
    lines += ["", f"Divisions that never went red but were flagged at {HEADLINE} mm: " +
              "; ".join(f"{a} of {b} where the {names[lv]}" for lv, (a, b) in sorted(by_level.items())) + ".",
              "", "Read the last column as false alarms during the storm: divisions the rule flagged that never reached red.",
              "Worst case assumes any of the 12 message numbers missing from the dataset was a red warning issued "
              "right after the last recorded message before each division's first red.", ""]
    year = HERE / "forecasts_2025.csv"
    if year.exists():
        fy = pd.read_csv(year, parse_dates=["hour_utc"])
        days = set()
        for (district, ds), g in fy.groupby(["district", "ds"]):
            s = g.set_index("hour_utc")[col].astype(float).fillna(0).sort_index()
            ahead = s[::-1].rolling(24, min_periods=24).sum()[::-1]
            hit = ahead[(ahead >= HEADLINE) & ((ahead.index < STORM[0]) | (ahead.index >= STORM[1]))]
            days |= {(district, ds, d.date()) for d in hit.index}
        lines += [f"Outside the storm (rest of 2025), the {HEADLINE} mm rule flagged {len({(a, b) for a, b, _ in days})} "
                  f"divisions on {len({d for *_, d in days})} different days ({len(days)} division-days).", ""]
    lines += ["## Each division that reached red (100 mm line)", "",
              "| District | DS division | First red (UTC) | Flagged (UTC) | Lead (h) | Worst case (h) |", "|---|---|---|---|---|---|"]
    for _, r in detail.iterrows():
        f = "" if pd.isna(r["flag"]) else f"{r['flag']:%d %b %H:%M}"
        lines.append(f"| {r['district']} | {r['ds']} | {r['first_red']:%d %b %H:%M} | {f} | "
                     f"{'' if pd.isna(r['lead_h']) else round(r['lead_h'])} | {'' if pd.isna(r['lead_worst_h']) else round(r['lead_worst_h'])} |")
    (HERE / f"results{'_day2' if day == 'day2' else ''}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:16]))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 4.2), dpi=150)
        ax.step(chart_flag + SL, range(1, len(chart_flag) + 1), where="post", color="#1E7A55", lw=2.2,
                label=f"Forecast rule: {HEADLINE} mm in 24 h")
        ax.step(chart_red + SL, range(1, len(chart_red) + 1), where="post", color="#C0392B", lw=2.2, ls="--",
                label="NBRO red warning (Level 3)")
        ax.step(chart_other + SL, range(1, len(chart_other) + 1), where="post", color="#8A8F98", lw=1.6,
                label=f"Rule also flagged: divisions that never went red (of {len(other)})")
        ax.set_ylabel("Number of DS divisions")
        ax.set_xlabel("Sri Lanka time, November 2025")
        ax.set_title(f"Cyclone Ditwah, Nov 2025: forecasts made a day ahead flagged {s['before']} of {n} red divisions before\n"
                     f"NBRO's red warning (middle lead {s['med']:.0f} h), but also {s['other_flag']} of {len(other)} that never went red",
                     loc="left", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(frameon=False, loc="upper left")
        import matplotlib.dates as mdates
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
        fig.tight_layout()
        fig.savefig(HERE / f"chart{'_day2' if day == 'day2' else ''}.png")
    except ImportError:
        print("(matplotlib not installed: no chart)")


if __name__ == "__main__":
    main()
