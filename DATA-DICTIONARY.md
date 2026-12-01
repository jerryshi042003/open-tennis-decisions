# Reading the public shot data

## Start with a question

For a short ball that a player followed to net, open `position-book.csv.gz`. Keep rows with `incoming_depth = Service box` and `approach = 1`. Group by `landing`. Count every eligible row, including misses and unknown locations. Group by `match` to count how many matches supplied the evidence. To follow a deep-middle choice, keep `landing = Deep middle`, then group by `next_family` and `third_family`.

`match`, `point` and `shot` identify a stroke in the Tennis Abstract chart. The serve is shot 1. Rally decisions in the position book begin at shot 3. Each later contact stays inside the same point. To count distinct points, deduplicate `match` and `point` after applying shot filters. A point can contribute more than one observation to a general question.

## Position book

| Columns | Interpretation |
| --- | --- |
| `hitter`, `wing`, `stroke`, `approach` | Recorded hitter, racket wing, stroke family and optional approach marker. Zero means no chart flag. |
| `previous_stroke`, `previous_approach` | The preceding player’s charted action. |
| `incoming_depth`, `incoming_arc` | The opponent’s bounce and pre-bounce peak, measured on the incoming flight. A high arc reaches at least 3 m. |
| `contact_depth`, `contact_side`, `contact_height` | The hitter’s racket–ball contact, binned from metres. Low is at or below 0.65 m. High is at or above 1.40 m. |
| `opponent_depth`, `opponent_side` | The opponent’s previous racket–ball contact. The opponent can move before the next hit. |
| `landing` | An observed in-court destination, a miss or an unobserved landing. Outer bands identify the receiver’s forehand or backhand side when handedness is known. |
| `direction` | A path label from the shot’s contact and measured bounce bands. |
| `next_family`, `next_wing`, `next_direction`, `next_landing`, `next_result` | What the opponent did on the immediately following tracked shot. A volley can prevent a bounce. |
| `third_family`, `won` | The original hitter’s following stroke, and whether that hitter won the eventual point. |

Depth is distance from the net. The service line is at 6.40 m, deep begins at 9.1425 m and the baseline is at 11.885 m. The middle band extends 1.646 m to either side of center. The singles sideline is 4.115 m from center. Contact-depth “Inside baseline” is the band between 9.1425 m and the baseline. For all contacts inside the baseline, include “Service box” and “Midcourt” too.

## Other row files

- `chart-decisions.csv.gz` contains the selected chart situations, both player names, original sequence, hitter outcome, opponent hand, path and charted baseline direction. Several situation tags can describe the same shot. A baseline-direction band can differ from a bounce band.
- `score-context.csv.gz` joins using `match` and `point`. Its score is server first. `serve_number`, `court_side`, `tiebreak` and `break_point` describe the point. `set_point`, `match_point` and `opportunity` use S or R for the server or receiver who could close the set, match or game/tiebreak. An empty opportunity means neither could close it on that point.
- `timed-flights.csv.gz` includes the official video ID and source frame, following frame, frames per second, mean horizontal km/h across the bounce, and horizontal contact-to-bounce angle in degrees.
- `body-corridors.csv.gz` uses the receiver’s estimated feet when the other player strikes. `offset_m` measures lateral separation from the outgoing path at the receiver’s depth. For natural sample frequencies, select `selection = hash sample`. The supplementary approach-enriched observations have a separate denominator.
- `passing-replies.csv.gz` contains marked short-ball approaches with a known target landing. The corner angle uses the defender’s next measured contact and the farther opposite baseline corner. The actual reply angle requires an observed in-court reply bounce. Missing values identify ineligible paths. Case and comparison keys are in `passing-angle-audit.json`.
- `pixel-events.csv.gz`, `rare-cue-events.csv.gz` and `three-match-events.csv.gz` identify reference, matched, missed and extra events in the F³Set tests. Use the corresponding audit for reference denominators and tolerances.
- `broadcast-predictions.csv.gz` gives the fitted motion model’s out-of-fold predictions. `external-model-pairs.csv.gz` and `all-clips-matched-events.csv.gz` contain matched events in the second corpus. The audits include missed detections and false positives.
- `broadcast-camera-seconds.csv.gz` has one prediction per second of three uninterrupted full broadcasts. High end-court camera views can include replays or preparation to serve.
- `annotations/` contains the review labels, camera frames and shoe positions used in the movement and receiver pilot analyses. Film remains with its publisher.

## Attribution and reuse

Credit Jeff Sackmann, Tennis Abstract and the Match Charting Project volunteer charters for chart-derived observations. Those data use [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Credit the [CourtVision archive](https://github.com/ryurko/hawkeye), [F³Set](https://github.com/F3Set/F3Set), [OpenSportsLab](https://huggingface.co/datasets/OpenSportsLab/soccernetpro-localization-tennis), the Grand Slam tournament sources and their respective publishers for their contributions. Pins, original-source links and rebuild commands are in the [project README](README.md).

In `paired-passing-audit.json` each case contributes its measured value minus the median of its eligible comparison shots. Missing measurements are excluded within that field. The denominator counts deep-middle cases. Angle is degrees, and center distance, contact height and displacement are metres. The displacement spans the approach contact and the same hitter’s next contact.
