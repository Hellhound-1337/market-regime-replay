# Market Regime Replay

I set out to compare stress indicators without accidentally letting them see the future.

## Demonstration

Requires Python 3.10 or later and a local browser. No accounts, services, or
third-party packages are required.

    python3 -B forge_app.py --port 0

Open the printed loopback URL. Run the default fictional comparison. The report separates calibration from holdout and compares detection delay with false alarms. Earlier official observations are discussed in the case; reference provider data is not needed or bundled here.

Stop the local server with Ctrl+C.

## One replay for alerts, a separate clock for evidence

**Data flow.** Input rows → trailing features bounded by observed gaps → threshold fit using calibration only → dated historical replay → independent label comparison and delay/false-flag counts. Publisher event dates are separately cut off so a later policy release cannot become an apparently earlier explanation.

**Decision and evidence.** The weighted comparator trades sensitivity against fewer false flags. Below the retrospective OFR proxy, the reported comparison was 64 versus 110 of 191 observations in 2007–08 and 7 versus 9 of 134 in 2020. Those denominators describe disagreement with this volatility proxy, not true market distress. Estimating the percentile from the evaluation sample would put future evidence into past thresholds; the replay keeps calibration separate.

**Sources, limits and next test.** Use the separate original dated Treasury and OFR evidence for interpretation, not as an assumed live pipeline. Backfill vintage is unverified. A next experiment would retain actual release vintages and define separate criteria for missing dates, time to detection, and false episodes before looking at outcomes.

**Reproduce the screened snapshot.** Run `python3 -B forge_app.py --port 0`, open the printed loopback URL, and run the default fictional comparison. Inspect calibration versus holdout and compare delay with false alarms. Ctrl+C ends the server. The portable demonstration does not need archival provider data; the historical dated-policy demonstration is a separate evidence path.

## Checkout map

- [forge_app.py](forge_app.py)

## Visual evidence

No screenshot is bundled with this review snapshot. The professional case study retains the existing labeled visual evidence.

[Professional case study](https://app.notion.com/p/43298b9d180981ae8ee5cab379273dff)

## Sources and redistribution

Private review snapshot; no public distribution license is granted here.
