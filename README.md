# Open Tennis Decisions

[Ask a match question](https://jerryshi042003.github.io/open-tennis-decisions/) · [Try the forecast](https://jerryshi042003.github.io/open-tennis-decisions/forecast.html) · [Study, definitions and data](https://jerryshi042003.github.io/open-tennis-decisions/study.html).

A short incoming ball, an approach and a deep-middle landing are three different observations. This project joins the ball measurements to the charted approach marker. The lookup reports every option, sample size, point wins and contributing matches. The position model predicts a landing band or eventual point winner using only information available at contact.

## Data sources

* Jeff Sackmann and volunteer charters recorded the [Tennis Abstract Match Charting Project](https://github.com/JeffSackmann/tennis_MatchChartingProject/tree/1813a1309b7ed7ebf1c7e884b32bf675d00e4edf). The [793,887-row release](https://github.com/jerryshi042003/open-tennis-decisions/releases/download/v0.1.0/chart-decisions.csv.gz) adds decoded situations, handedness-adjusted targets and inferred paths. The original sequence is retained. Match metadata names the charter. The derived charting data carries [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
* [Ryurko and collaborators’ public tracking archive](https://github.com/ryurko/hawkeye/tree/981c81204ffe846d1cfdedca1b61eb616511bfd4) provides ball locations and play-by-play. The build acquires the original from its source. This repository publishes analyses and selected examples.
* [F³Set’s tennis benchmark](https://github.com/F3Set/F3Set/tree/04c6013d0aab13a3f92be58aed958becbcac392d/data/f3set-tennis) supplies human action labels, contact frames, handedness and video identifiers. Tournament publishers host the full match videos. The project links to the publisher's own player. It includes no broadcast video or third-party weights.

## Rebuild

Use Python 3.12, Git, NumPy 2.2.6 and scikit-learn 1.7.2. Run commands from the repository root. GitHub Actions also supports manual chart and tracking rebuilds.

```sh
python -m unittest discover -s tests
python src/fetch.py cache
python src/chart.py cache/mcp
python src/chart_answers.py
python src/tracking.py cache --output cache/derived
python src/track_answers.py cache/derived
python src/forecast.py cache/derived
python src/video_labels.py --help
python src/video_geometry.py --help
python -m http.server --directory docs
```

## Reading the files

Shot 1 is the serve. A chart row is one match, point and shot. Multiple roles on a row are separated with a vertical bar. The target is the charted direction toward a band at the receiver’s baseline. Crosscourt and down the line use successive placements. The measured landing bands use bounce coordinates. A path and a target can answer different coaching questions. Player hand identifies the forehand or backhand side. It does not guarantee which stroke the receiver played.

Each question has a small totals JSON and a compressed JSON containing the underlying match/player counts. A row starts with match index and player index. Each successive triple is choice index, number of observations and points won by the hitter. These tables retain missed or unknown shots where the situation definition permits them. Percentage denominators are question-specific. Point wins are descriptive.

In the browser, `forecast-core.js` evaluates the exported sklearn trees. `forecast-checks.json` contains reference probabilities from Python. The audit files in `docs/data/` record coverage, exclusions and validation.
