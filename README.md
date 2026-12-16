# Market Regime Replay

**Fewer alerts can mean fewer false alarms. They can also mean a later warning.**

In the historical 2007–08 review, the weighted indicator flagged 64 of 191 observations below a retrospective stress threshold. Its comparator flagged 110. In 2020 the difference narrowed to seven versus nine out of 134. These counts measure disagreement with a proxy. They cannot tell us what an analyst knew at the time.

Run the fictional replay and compare the date of the first alert with the false alarms. The most useful check is whether the threshold was already fixed when the evaluation period began.

## Run the example

Requires Python 3.10 or later and a local browser. No accounts, services, or
third-party packages are required.

    python3 -B forge_app.py --port 0

Open the printed loopback URL. Run the default fictional comparison. The report separates calibration from holdout and compares detection delay with false alarms. Earlier official observations are discussed in the case; reference provider data is not needed or bundled here.

Stop the local server with Ctrl+C.

## Two dates matter

The first is the observation date. The replay builds each feature from earlier data, respects gaps and estimates the threshold from a separate calibration window. Only observations with a known reference label contribute to the false-alarm and delay scores.

The second is the publication date. A later policy release cannot explain an earlier observation in the dated replay. The historical comparison drew on Treasury and Office of Financial Research data. The available archives do not establish exactly which revisions were available on each original release date.

## Check the calculations

From the repository root, run the local tests.

    python3 -B -m unittest discover -s tests

Three checks depend on the pinned Treasury archive at `forge_data/treasury_10y_2020_early.csv`. The full suite reports two errors and one failed assertion without that file. The fictional replay remains available.
