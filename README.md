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

The [field dictionary](DATA-DICTIONARY.md) defines the columns, units, missing values, join keys, raw references and percentage denominators.

Shot 1 is the serve. A chart row is one match, point and shot. Multiple roles on a row are separated with a vertical bar. The target is the charted direction toward a band at the receiver’s baseline. Crosscourt and down the line use successive placements. The measured landing bands use bounce coordinates. A path and a target can answer different coaching questions. Player hand identifies the forehand or backhand side. It does not guarantee which stroke the receiver played.

Each question has a small totals JSON and a compressed JSON containing the underlying match/player counts. A row starts with match index and player index. Each successive triple is choice index, number of observations and points won by the hitter. These tables retain missed or unknown shots where the situation definition permits them. Percentage denominators are question-specific. Point wins are descriptive.

In the browser, `forecast-core.js` evaluates the exported sklearn trees. `forecast-checks.json` contains reference probabilities from Python. The audit files in `docs/data/` record coverage, exclusions and validation.

## Position book and video checks

The [position book](https://jerryshi042003.github.io/open-tennis-decisions/data/position-book.csv.gz) contains 81,230 coarse rally observations in 155 matched singles matches. Its 25 columns identify the match, point, shot, hitter, observed stroke and approach, positions, height and incoming arc, measured landing, two subsequent contacts and the point winner. The opponent position is their previous contact. Heights at or below 0.65 m are low and heights at or above 1.40 m are high. Depth bands end at 6.40, 9.1425 and 11.885 m. Outgoing directions, following contacts and point winners are response fields. Exclude them when fitting a pre-contact model. The chart-derived position book carries the same CC BY-NC-SA 4.0 attribution as the chart release.

```sh
python src/strategy.py cache/derived
python src/position_book.py cache/derived
python src/rebound.py cache cache/derived
python src/curated_cases.py
python src/style_neighbors.py docs/data
python src/video_labels.py cache --work cache/join
python src/film_index.py cache/join/video-xref.csv.gz
python src/video_geometry.py cache --work cache/join
python src/broadcast_benchmark.py cache/broadcast --output docs/data
python src/external_f3.py cache --output docs/data
```

The public workflow files pin Python, scikit-learn, OpenCV and the CPU PyTorch packages used for their respective tests. The [second event benchmark](https://huggingface.co/datasets/OpenSportsLab/soccernetpro-localization-tennis/tree/98b9eb70b0dfc60c7ae342309b466ba05d68765d) provides original source clips and manual reference events. Its dataset card lists AGPL-3.0. Download those materials from their publisher under the applicable terms. The original probability outputs and evaluations identify the input clip and reference time. They contain no match footage.

For the four-match body pilot, fetch the original [TennisCourtDetector](https://github.com/yastrebksv/TennisCourtDetector/tree/e5cd4f1ce26b15361700d3d89e068cbf0e82749e) repository into `cache/court-detector` and its linked checkpoint into `cache/court-weights.pt`. Place the original [YOLOv10n ONNX checkpoint](https://huggingface.co/onnx-community/yolov10n/tree/57657320425ee34056408a57ad9d29c4d4815bd8) at `cache/yolo10n.onnx`. The input videos belong in `cache/video/VIDEO_ID.mp4`. Run `python src/body_geometry.py cache --work cache/join --output docs/data`. The script checks painted lines withheld from its outer-boundary refinement. The checked manual foot marks are in `annotations/receiver-feet-review.csv`.

Original project code is available under the MIT license. Source videos, source annotations, checkpoints and third-party software retain their own terms.

## Additional independent checks

The pinned [Grand Slam website archive](https://huggingface.co/datasets/Aneeshers/tennis-sackmann-archive/blob/8ac86f7c62889b5d5c4cfec4c6403edcb8c5d993/slam_pointbypoint/UPSTREAM_README.md) supplies net and serve fields independent of chart notation. The full match's ordered server and winner sequence must agree before the build counts a comparison. The STATS point-winner recreation uses pre-contact, post-bounce, training-only style and score stages. Its final stage includes measurements after the stroke. The forecasting demo uses predictors available at contact.

```sh
python src/tournament_audit.py cache --output docs/data
python src/paper_replication.py cache cache/derived --output docs/data
python src/coverage.py
python src/spatial_map.py cache/derived --output docs/data
python src/broadcast_camera.py cache --output docs/data
```

For the camera check, place the three authorized full publisher videos from the F³Set test split in `cache/video`, named by the YouTube IDs in `annotations/broadcast-camera-review.csv`. The camera script samples each source from beginning to end with FFmpeg at 1 Hz. To reproduce the MJPEG intermediate used in the reported run, prepare each video with `ffmpeg -i SOURCE.mp4 -an -vf fps=1,scale=160:90 -c:v mjpeg -q:v 5 VIDEO_ID.avi`, then pass that folder with `--sampled`. Only the second-by-second predictions, review labels and source keys are distributed. A high end-court camera view includes both baselines in the normal elevated, centered playing angle. Live play and a camera angle are separate classifications.

## Ask the published data locally

The following queries use Python's standard library. Each one reports matched observations, distinct matches, option shares and point wins. The additional score file covers 17,995 distinct points contributing rally shots. Join it on `match` and `point`. Roles in the score file refer to the server (S) or returner (R). The `opportunity` field identifies who could close the game or tiebreak on that point. All scores precede the point.

```sh
python src/ask.py short-approach
python src/ask.py short-attack --score break-point
python src/ask.py short-approach --where 'landing=Deep middle' --by next_family
python src/ask.py drop-reply --player 'Rafael Nadal' --by direction
python src/ask.py all --where 'contact_height=Low' --where 'contact_side=Outside singles sideline' --where 'wing=Forehand' --by landing
python src/score_context.py cache
python src/shoe_review.py cache
python src/passing_angles.py cache/derived --output docs/data
```

The score context joins pre-point chart scores to the tracking source’s server, winner, game, set, serve number, score and point number. On a deciding Australian Open tiebreak the minimum is ten, in the linked 2019–2021 matches. The shoe pilot publishes original pixel marks of the same leading shoe and per-frame camera calibration results. The review windows cover sixteen selected hitter contacts and support inspection of individual movement examples.

The [offline research bundle](https://github.com/jerryshi042003/open-tennis-decisions/releases/download/v0.2.1/open-tennis-decisions-data.zip) includes the public tables, computations, source credits and an offline lookup. The original chart release remains independently available. For the six-match out-of-domain test, use the every-clip workflow. Download its six named artifacts into one directory and run `python src/combine_video.py DIRECTORY`. This checks that each match has predictions covering every available source clip. The camera scan covers the complete timelines of three separate official YouTube broadcasts. The contact-scoring denominator includes the explicitly annotated intervals.

```sh
python src/score_validation.py cache
python src/passing_examples.py
python src/release_bundle.py open-tennis-decisions-data.zip
```

The [broadcast frame index](https://jerryshi042003.github.io/open-tennis-decisions/data/film-index.csv.gz) joins 1,469 position-book observations in 344 charted points across seven matches to unique source recordings. Match, point and shot are the join keys. Source video, annotated clip, absolute frame and frame rate preserve the original timing. Links open two seconds before the annotated contact.

## Shot patterns

[Browse and log shot patterns](https://jerryshi042003.github.io/open-tennis-decisions/patterns.html). The [catalogue](docs/data/patterns.json) contains 70 definitions across six situations, with 14 distinct film timestamps on 15 cards. Each card identifies the incoming situation, the ordered actions and what to look for. Nineteen are adaptations of a related coaching principle. Five are original practice variations. Film links open on the publisher’s site. Personal entries and custom patterns stay in the browser that recorded them. The player can download their history from My patterns.

Run `python3 src/pattern_counts.py` to rebuild the [direction counts](docs/data/pattern-counts.json) from the distributed position book. In the 2/1 definition the same player hits twice crosscourt and gets two crosscourt replies. The next tracked groundstroke supplies the denominator, including misses. In 308 eligible windows the hitter went down the line 75 times, across 53 matches. Multiple windows can occur in a point and a longer run can contain a shorter run. Counts describe observed directions and cannot establish a memorized plan. The source tracking and charting restrictions above apply.

The full-sequence film check covered Nadal–Thiem (chart points 80 and 148), Thiem–Djokovic (point 289, fifth set 3–4, opening point), Tsitsipas–Medvedev (point 160), Muguruza–Kenin (point 43) and Djokovic–Medvedev (point 55). For the swinging volley the audit checked the floating reply, pre-bounce swing and forward movement. For the slice approach it checked both the slice and the advance after contact. Match timestamps on other cards also draw on the existing project's reviewed film catalogue. Counts are available for the three ratio patterns. Video-free definitions can still be practiced and logged.

The web and native pattern views read [70 authored court sequences](docs/data/pattern-scenes.json). For each shot, `from` is contact and `to` is the intended landing on a normalized doubles court. The near baseline is y=1. Intercepting volleys end the incoming flight before a bounce. Each sequence illustrates one way to practice the named pattern. Its player positions and heights are illustrative. The tournament film plays inside the pattern from its timestamp to the end of its excerpt using the publisher’s player. Poster frames identify the referenced moment. The public catalog contains no personal match film or player ratings.
