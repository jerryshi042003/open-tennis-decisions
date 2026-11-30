# Open Tennis Decisions

Ask what players did when they received a short return, followed an approach to the net or chased a drop shot. The study distinguishes the target side, the path from the hitter and the opponent’s actual reply.

## Charting data

The pinned [Tennis Abstract Match Charting Project](https://github.com/JeffSackmann/tennis_MatchChartingProject/tree/1813a1309b7ed7ebf1c7e884b32bf675d00e4edf) supplies the point sequences. Jeff Sackmann and the volunteer charters collected them. The derived tables and accompanying example sequences carry [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The build selects situations, decodes notation, derives direction and joins match metadata. Each record retains the match, point number, shot number and original sequence. Match metadata identifies the charter.

## Rebuild

Python 3.12 or later and Git are sufficient for the charting table.

```sh
python src/fetch.py cache --only mcp
python src/chart.py cache/mcp
python -m unittest discover -s tests
```

The outputs are in `docs/data/`. Shot numbers start at one with the serve. The lateral target describes the charted direction at the opponent's baseline. The chart's middle band covers approximately 40% of the singles width. Return depth is documented. Some charters add depth digits to later rally shots and those digits are preserved as raw codes.
