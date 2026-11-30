"""Match Charting Project decoder adapted from Tennis Shot Index.
The charting notation and data come from the Tennis Abstract Match Charting Project.
"""

SHOT_LETTERS = {
    "f": ("forehand", "forehand groundstroke"),
    "b": ("backhand", "backhand groundstroke"),
    "r": ("fh-slice", "forehand slice"),
    "s": ("bh-slice", "backhand slice"),
    "v": ("fh-volley", "forehand volley"),
    "z": ("bh-volley", "backhand volley"),
    "o": ("overhead", "standard overhead/smash"),
    "p": ("overhead", "backhand overhead/smash"),
    "u": ("drop-shot", "forehand drop shot"),
    "y": ("drop-shot", "backhand drop shot"),
    "l": ("lob", "forehand lob"),
    "m": ("lob", "backhand lob"),
    "h": ("half-volley", "forehand half-volley"),
    "i": ("half-volley", "backhand half-volley"),
    "j": ("swing-volley", "forehand swinging volley"),
    "k": ("swing-volley", "backhand swinging volley"),
    "t": ("tweener", "trick shot / tweener"),
    "q": (None, "unknown shot"),
}
# Which wing the letter implies. MCP names the wing directly, so handedness is
# never inferred here.
WING = {
    "f": "forehand", "r": "forehand", "v": "forehand", "u": "forehand",
    "l": "forehand", "h": "forehand", "j": "forehand", "o": "forehand",
    "b": "backhand", "s": "backhand", "z": "backhand", "y": "backhand",
    "m": "backhand", "i": "backhand", "k": "backhand", "p": "backhand",
}
SERVE_DIR = {"4": "wide", "5": "body", "6": "T", "0": "unknown"}
# 1 = the receiving player's RIGHT side, 3 = their LEFT side. A right-hander's
# forehand side and a left-hander's backhand side are the same physical side, so
# this holds for either handedness.
RALLY_DIR = {"1": "receiver-right", "2": "middle", "3": "receiver-left", "0": "unknown"}
RETURN_DEPTH = {
    "7": "in-service-boxes",
    "8": "behind-service-line-shallow",
    "9": "near-baseline",
    "0": "unknown",
}
ERROR_TYPES = {
    "n": "net", "w": "wide", "d": "deep", "x": "wide-and-deep",
    "g": "foot-fault", "e": "unknown", "!": "shank",
}
SERVE_FAULTS = set("nwdxge!")
RALLY_ERRORS = set("nwdxe!")
TERMINATORS = {"*": "winner", "@": "unforced-error", "#": "forced-error"}
SHOT_MODS = set("+-=;^")
WHOLE_POINT = {
    "S": "point-not-charted-server-won",
    "R": "point-not-charted-returner-won",
    "P": "point-penalty-against-server",
    "Q": "point-penalty-against-returner",
}
# Our corpus's own `outcome` vocabulary, for the fields where the two line up.
OUTCOME_FROM_ERROR = {
    "net": "error-net", "deep": "error-long", "wide": "error-wide",
    "wide-and-deep": "error-wide", "unknown": "unknown", "shank": "unknown",
    "foot-fault": "unknown",
}


class ParseError(Exception):
    def __init__(self, reason, pos=None):
        super().__init__(reason)
        self.reason = reason
        self.pos = pos


def parse_point(code, serve_number):
    """Decode one `1st`/`2nd` cell into a list of shot dicts.

    Raises ParseError when a character is reached that the Instructions sheet does
    not define. Callers count those; they are never silently skipped.
    """
    code = (code or "").strip()
    if not code:
        return [], {}
    meta = {"serve_number": serve_number}

    if code in WHOLE_POINT:
        return [], {**meta, "whole_point_code": WHOLE_POINT[code]}

    i, n = 0, len(code)
    lets = 0
    while i < n and code[i] == "c":
        lets += 1
        i += 1
    if lets:
        meta["lets"] = lets
    if i < n and code[i] == "V":
        meta["time_violation"] = True
        i += 1
        if i >= n:
            return [], meta

    serve = {
        "shot": "serve", "mcp_shot_code": "serve", "wing": None,
        "shot_index": 0, "is_serve": True, "is_return": False,
    }
    if i < n and code[i] in SERVE_DIR:
        serve["serve_placement"] = SERVE_DIR[code[i]]
        serve["mcp_direction_code"] = code[i]
        i += 1
    else:
        serve["serve_placement"] = "not-recorded"

    while i < n and code[i] in "+;":
        if code[i] == "+":
            serve["serve_and_volley"] = True
        else:
            serve["net_cord"] = True
        i += 1

    serve_in = True
    if i < n and code[i] in SERVE_FAULTS:
        serve_in = False
        serve["error_type"] = ERROR_TYPES[code[i]]
        serve["outcome"] = OUTCOME_FROM_ERROR.get(ERROR_TYPES[code[i]], "unknown")
        serve["terminal"] = True
        i += 1
        while i < n and code[i] in SHOT_MODS:
            if code[i] == ";":
                serve["net_cord"] = True
            i += 1
    elif i < n and code[i] in TERMINATORS:
        t = TERMINATORS[code[i]]
        serve["outcome"] = "winner" if t == "winner" else "in-play"
        serve["serve_outcome"] = "ace" if code[i] == "*" else "unreturnable"
        serve["terminal"] = True
        i += 1
    serve["serve_in"] = serve_in
    shots = [serve]

    if not serve_in and i < n:
        raise ParseError("trailing-characters-after-fault", i)

    idx = 1
    while i < n:
        if code[i] == "C":
            meta["challenge_incorrect"] = True
            i += 1
            if i < n:
                raise ParseError("trailing-characters-after-challenge", i)
            break
        ch = code[i]
        if ch not in SHOT_LETTERS:
            raise ParseError(f"undocumented-character:{ch!r}", i)
        i += 1
        sh = {
            "shot": SHOT_LETTERS[ch][0] or "unknown",
            "mcp_shot_code": ch,
            "mcp_shot_desc": SHOT_LETTERS[ch][1],
            "wing": WING.get(ch),
            "shot_index": idx,
            "is_serve": False,
            "is_return": idx == 1,
        }
        while i < n and (code[i] in SHOT_MODS or code[i] == "!"):
            m = code[i]
            if m == "!":
                sh["shank"] = True
            elif m == "+":
                sh["approach"] = True
            elif m == "-":
                sh["court_position"] = "at-net"
            elif m == "=":
                sh["court_position"] = "baseline"
            elif m == ";":
                sh["net_cord"] = True
            elif m == "^":
                sh["stop_volley"] = True
            i += 1
        if i < n and code[i] in RALLY_DIR:
            sh["mcp_direction_code"] = code[i]
            sh["mcp_direction"] = RALLY_DIR[code[i]]
            i += 1
        if i < n and code[i] in RETURN_DEPTH:
            if sh["is_return"]:
                sh["return_depth"] = RETURN_DEPTH[code[i]]
                sh["depth_documented"] = True
            else:
                # Observed on ~240k cells but defined NOWHERE: neither the
                # Instructions worksheet nor the Tennis Abstract quick-start guide
                # nor the rally-stats glossary gives rally shots a depth digit,
                # and usage is concentrated in a handful of charters. Kept verbatim,
                # meaning marked unknown. See mcp-notation.md.
                sh["depth_code_undocumented"] = code[i]
                sh["depth_documented"] = False
            i += 1
        while i < n and code[i] in SHOT_MODS:
            if code[i] == ";":
                sh["net_cord"] = True
            elif code[i] == "^":
                sh["stop_volley"] = True
            elif code[i] == "+":
                sh["approach"] = True
            elif code[i] == "-":
                sh["court_position"] = "at-net"
            elif code[i] == "=":
                sh["court_position"] = "baseline"
            i += 1
        if i < n and code[i] in RALLY_ERRORS:
            sh["error_type"] = ERROR_TYPES[code[i]]
            i += 1
        if i < n and code[i] in TERMINATORS:
            t = TERMINATORS[code[i]]
            sh["terminal"] = True
            if t == "winner":
                sh["outcome"] = "winner"
            elif t == "forced-error":
                sh["outcome"] = "forced-error"
                sh["forced"] = True
            else:
                sh["outcome"] = OUTCOME_FROM_ERROR.get(sh.get("error_type"), "unknown")
                sh["forced"] = False
            i += 1
        shots.append(sh)
        idx += 1

    # default court position from the shot type, as the Instructions sheet states
    for sh in shots[1:]:
        if "court_position" not in sh:
            sh["court_position"] = (
                "at-net"
                if sh["shot"] in ("fh-volley", "bh-volley", "half-volley",
                                  "swing-volley", "overhead")
                else "baseline"
            )
            sh["court_position_assumed"] = True
    for sh in shots:
        if not sh.get("terminal"):
            sh["outcome"] = "in-play"
            sh["terminal"] = False
    return shots, meta


# ------------------------------------------------------- derived court geometry
# Absolute sides "X" and "Y". For player 1: right = X, left = Y.
# For player 2 (facing the other way): right = Y, left = X.
def _lands(striker, dir_code):
    """Absolute side a shot lands on, or None when middle/unknown/absent."""
    if dir_code == "1":       # to the receiver's right
        return "Y" if striker == 1 else "X"
    if dir_code == "3":       # to the receiver's left
        return "X" if striker == 1 else "Y"
    return None


def _serve_court(pts, is_tiebreak):
    """deuce / ad, from point score parity. None when unreadable."""
    vals = {"0": 0, "15": 1, "30": 2, "40": 3, "AD": 4, "A": 4}
    p = (pts or "").strip().upper()
    if "-" not in p:
        return None
    a, b = p.split("-", 1)
    if is_tiebreak:
        if not (a.isdigit() and b.isdigit()):
            return None
        total = int(a) + int(b)
    else:
        if a not in vals or b not in vals:
            return None
        total = vals[a] + vals[b]
    return "deuce" if total % 2 == 0 else "ad"


def annotate_geometry(shots, server, serve_court):
    """Fill striker, and derive crosscourt / down-the-line where determined."""
    pos = None
    for sh in shots:
        striker = server if sh["shot_index"] % 2 == 0 else (3 - server)
        sh["striker_player"] = striker
        if sh["is_serve"]:
            sh["serve_court"] = serve_court or "unknown"
            # a WIDE serve is the only placement that fixes the returner's side;
            # body and T leave them near the middle, so we say unknown.
            if sh.get("serve_placement") == "wide" and serve_court:
                returner = 3 - server
                own = "right" if serve_court == "deuce" else "left"
                if returner == 1:
                    pos = "X" if own == "right" else "Y"
                else:
                    pos = "Y" if own == "right" else "X"
            else:
                pos = None
            continue
        sh["striker_side_abs"] = pos
        land = _lands(striker, sh.get("mcp_direction_code"))
        if sh.get("mcp_direction") == "middle":
            sh["direction_ours"] = "middle"
        elif land and pos:
            sh["direction_ours"] = "down-the-line" if land == pos else "crosscourt"
            sh["direction_derived"] = True
        else:
            sh["direction_ours"] = "unknown"
        pos = land if land else (
            "MID" if sh.get("mcp_direction") == "middle" else None
        )
        if pos == "MID":
            pos = None
    return shots
