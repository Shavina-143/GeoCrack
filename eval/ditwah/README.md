# Cyclone Ditwah test: rain forecasts vs NBRO's red warnings

**Question:** would a fixed rain-forecast rule (NBRO's own 75 / 100 / 150 mm in 24 hours) have flagged
DS divisions before NBRO's red (Level 3) landslide warning during Cyclone Ditwah (Nov 2025), and how often
does it flag divisions that never went red?

**Result (100 mm line, forecasts made one day ahead, plus 6 hours for publishing):** 91 of the 92 divisions
that reached red were flagged before NBRO's red warning (middle lead time 32 hours; worst case for missing
messages: 83 of 92, 24 hours). But the rule also flagged 32 of the 48 divisions that never went red
(12 of 14 that reached Level 2). Full table: [results.md](results.md). Chart: [chart.png](chart.png).

**What this means:** in a storm like Ditwah, the forecast tells an officer *when* to get ready, early and
for almost every division that later went red. It cannot tell *which* divisions or slopes will fail: it
flagged most neighbouring divisions too. That is why GeoCrack asks residents to show where the ground is
moving, and why the GN officer decides. The forecast prepares the officer; it never sends warnings by itself.

## Data
- **NBRO warnings:** 132 landslide early-warning messages (3,300 rows) from the public
  [`ditwahLandslide`](https://github.com/cran/ditwahLandslide) dataset (Talagala et al., built from the
  Disaster Management Centre's PDF reports). One row has no level and is skipped; one row dated 2012 is
  7 Dec 2025 (its message ID says so). 12 message numbers are missing from the dataset, so a worst case is
  also reported.
- **Forecasts:** Open-Meteo [Previous Runs API](https://open-meteo.com/en/docs/previous-runs-api),
  `precipitation_previous_day1` (forecast made about 24 hours before each hour) at the centre of each DS
  division, 15 Nov - 7 Dec 2025.
- **Divisions:** the 136 DS divisions NBRO named, plus the 4 divisions in the six hill districts it never named.

## Steps
```bash
python -m eval.ditwah.build_divisions <path to ditwah_landslides_warnings.rda>   # divisions.csv (done)
python -m eval.ditwah.fetch_forecasts      # forecasts.csv (done; on 17 Dec it was fetched through a browser
                                           #   from the same API because Python timed out on our network)
python -m eval.ditwah.run_test             # results.md + chart.png
```

## Limits
- One storm only. The rule cannot say which slope will fail, and small landslides need no 100 mm day.
- A division's centre point stands for the whole division.
- NBRO had issued Level 1 and 2 warnings earlier; against the first Level 2+ warning, 73 of 92 were earlier.
- Not yet checked: false alarms on normal days through the year (`fetch_forecasts --year`), and a review
  of the method by an NBRI engineer.
- The test was written and run with Claude (Anthropic) as the coding assistant; the team checked each step.
