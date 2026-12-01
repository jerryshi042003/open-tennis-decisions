"""Conservative joins from public tracking and video identifiers into human charts."""
from collections import Counter, defaultdict
from common import ascii_key, read_csv
from chart import matches
from notation import ParseError, parse_point

def same_player(short, full):
    # The catalogue uses N.DJOKOVIC and J. DEL POTRO. Require first initial plus complete surname suffix.
    compact=ascii_key(short)
    if compact==ascii_key(full):return True
    initial, sep, family=short.rpartition('.')
    if not sep or not family.strip():return False
    full_key=ascii_key(full);surname=ascii_key(family)
    return bool(surname and full_key.startswith(ascii_key(initial)[:1]) and full_key.endswith(surname))

def tracking_matches(data_root):
    charts=matches(data_root/'mcp')
    candidates=defaultdict(list)
    for mid,m in charts.items():
        candidates[(m['date'][:4],ascii_key(m['event'] or ''),m['tour'])].append((mid,m))
    mapping={}
    for r in read_csv(data_root/'tracking/misc/catalogue_all_matches_available.csv'):
        if 'singles' not in r['match_type'].lower():continue
        pool=candidates[(r['year'],ascii_key(r['tournament']),{'atp':'m','wta':'w'}[r['league']])]
        found=[]
        for mid,m in pool:
            for ia,ib in [(0,1),(1,0)]:
                if same_player(r['player1'],m['players'][ia]) and same_player(r['player2'],m['players'][ib]):
                    found.append((mid,{r['player1_id']:ia+1,r['player2_id']:ib+1}))
        if len(found)==1:mapping[r['match_id']]=found[0]
    # A pair of IDs that might describe two matches is insufficient for event-level linkage.
    seen=Counter(mid for mid,_ in mapping.values())
    return charts,{k:v for k,v in mapping.items() if seen[v[0]]==1}

def point_index(source, ids, *, with_game_score=False):
    points=defaultdict(dict);conflicts=set()
    for file in sorted(source.glob('charting-?-points-*.csv')):
        for r in read_csv(file):
            mid=r['match_id']
            if mid not in ids:continue
            try: pt=int(r['Pt'])
            except (TypeError,ValueError):continue
            fields=tuple(r[k] or '' for k in ['Set1','Set2','Gm1','Gm2','Pts','Svr','PtWinner','1st','2nd'])
            if pt in points[mid] and fields!=points[mid][pt]:conflicts.add((mid,pt))
            points[mid][pt]=fields
    out={}
    for mid,rows in points.items():
        game_counts=Counter();items={}
        for pt,fields in sorted(rows.items()):
            s1,s2,g1,g2,score,sv,winner,first,second=fields
            if not all(str(v).isdigit() for v in (s1,s2,g1,g2,sv,winner)):continue
            game=(1+int(s1)+int(s2),1+int(g1)+int(g2))
            game_counts[game]+=1
            if (mid,pt) in conflicts:continue
            serve=2 if second.strip() else 1
            code=(second if serve==2 else first).strip()
            key=(*game,game_counts[game],serve)
            items[key]=(pt,int(sv),int(winner),score,code)
            if with_game_score:items[key]+=(tuple(map(int,(s1,s2,g1,g2))),)
        out[mid]=items
    return out

def score_pair(server, receiver, tiebreak):
    try:a,b=int(server),int(receiver)
    except (ValueError,TypeError):return None
    if tiebreak:return f'{a}-{b}'
    if min(a,b)>=3:
        if abs(a-b)>1:return None
        return 'AD-40' if a>b else '40-AD' if a<b else '40-40'
    if max(a,b)>3 or min(a,b)<0:return None
    points=['0','15','30','40']
    return points[a]+'-'+points[b]

def chart_for_point(index, identity, source, strikes, audit):
    key=tuple(int(source[k]) for k in ('set_num','game_num','point_num','serve_num'))
    if not (entry:=index.get(key)):
        audit['missing_chart_point']+=1;return None
    pt,server,winner,score,code=entry
    if identity.get(source['server_id'])!=server or identity.get(source['point_winner_id'])!=winner:
        audit['server_or_winner_disagrees']+=1;return None
    if score_pair(source['server_score'],source['returner_score'],source['is_tiebreak']=='1')!=score.upper():
        audit['score_disagrees']+=1;return None
    try:shots,_=parse_point(code,key[-1])
    except ParseError:
        audit['chart_decode_failed']+=1;return None
    if len(shots)!=len(strikes) or sorted(strikes)!=list(range(1,len(shots)+1)):
        audit['stroke_count_disagrees']+=1;return None
    if any(sh.get('terminal') for sh in shots[:-1]):
        audit['early_terminal']+=1;return None
    audit['aligned_points']+=1
    return pt,shots
