"""Leak-free pregame features. All state is read at the start of a day, updated after the day."""
import pandas as pd, numpy as np, time
from collections import defaultdict, deque

C = '/tmp/claude-1000/s/192194498141/scratchpad/exp/cache/'
W = '/tmp/claude-1000/s/192194498141/scratchpad/exp/win/'
t0 = time.time()

g = pd.read_parquet(C + 'games.parquet')
g = g[g.season <= 2025].copy()
g['day'] = pd.to_datetime(g.gameDateTimeEst.astype(str).str[:10])
g = g.sort_values(['day', 'gameId']).reset_index(drop=True)
HOME = dict(zip(g.gameId, g.hometeamId.astype(int)))
AWAY = dict(zip(g.gameId, g.awayteamId.astype(int)))

te = pd.read_parquet(C + 'team_ext.parquet')
te = te[te.season <= 2025]
tb = te.set_index(['gameId', 'teamId']).to_dict('index')

# player rows: minutes > 0 only; team from home flag (2021 has blank playerteamId)
p = pd.read_parquet(C + 'player.parquet')
p["numMinutes"] = pd.to_numeric(p.numMinutes, errors="coerce")
p = p[(p.season <= 2025) & (p.numMinutes.fillna(0) > 0)].copy()
p['tid'] = np.where(p.home == 1, p.gameId.map(HOME), p.gameId.map(AWAY))
p['gs'] = (p.points + .4*p.fieldGoalsMade - .7*p.fieldGoalsAttempted - .4*(p.freeThrowsAttempted-p.freeThrowsMade)
           + .7*p.reboundsOffensive + .3*p.reboundsDefensive + p.steals + .7*p.assists + .7*p.blocks
           - .4*p.foulsPersonal - p.turnovers)
pe = pd.read_parquet(C + 'player_ext.parquet', columns=['gameId', 'personId', 'playerImpactEstimate', 'netRating', 'season'])
pe = pe.drop_duplicates(['gameId', 'personId'])
p = p.drop_duplicates(['gameId', 'personId']).merge(pe.drop(columns='season'), on=['gameId', 'personId'], how='left')
for c in ['gs', 'plusMinusPoints', 'playerImpactEstimate', 'netRating', 'points']:
    p[c] = p[c].fillna(0)
prow = defaultdict(list)
for r in p[['gameId', 'personId', 'tid', 'numMinutes', 'gs', 'points', 'plusMinusPoints', 'netRating', 'playerImpactEstimate']].itertuples(index=False):
    prow[r.gameId].append(r)

pl = pd.read_parquet(C + 'players.parquet').drop_duplicates('personId')
BIRTH = dict(zip(pl.personId, pd.to_datetime(pl.birthDate, errors='coerce')))
FROM = dict(zip(pl.personId, pl.fromYear))

# injuries: latest report published before 00:00 ET of the game day
inj = pd.read_parquet(C + 'injuries.parquet', columns=['report_datetime', 'game_date', 'current_status', 'person_id'])
inj['rt'] = pd.to_datetime(inj.report_datetime.astype(str))
inj['gd'] = pd.to_datetime(inj.game_date.astype(str))
inj = inj[inj.rt < inj.gd]
inj = inj[inj.rt == inj.groupby('gd').rt.transform('max')].dropna(subset=['person_id'])
INJ = defaultdict(dict)
for r in inj.itertuples(index=False):
    INJ[r.gd][int(float(r.person_id))] = r.current_status

# arena (lat, lon, tz offset, altitude flag) by team
L = {37: (33.76, -84.40, -5, 0), 38: (42.37, -71.06, -5, 0), 39: (41.50, -81.69, -5, 0), 40: (29.95, -90.08, -6, 0),
     41: (41.88, -87.67, -6, 0), 42: (32.79, -96.81, -6, 0), 43: (39.75, -105.01, -7, 1), 44: (37.77, -122.39, -8, 0),
     45: (29.75, -95.36, -6, 0), 46: (34.04, -118.27, -8, 0), 47: (25.78, -80.19, -5, 0), 48: (43.05, -87.92, -6, 0),
     49: (44.98, -93.28, -6, 0), 50: (40.68, -73.98, -5, 0), 51: (40.75, -73.99, -5, 0), 52: (28.54, -81.38, -5, 0),
     53: (39.76, -86.16, -5, 0), 54: (39.90, -75.17, -5, 0), 55: (33.45, -112.07, -7, 0), 56: (45.53, -122.67, -8, 0),
     57: (38.58, -121.50, -8, 0), 58: (29.43, -98.44, -6, 0), 59: (35.46, -97.52, -6, 0), 60: (43.64, -79.38, -5, 0),
     61: (40.77, -111.90, -7, 1), 62: (35.14, -90.05, -6, 0), 63: (38.90, -77.02, -5, 0), 64: (42.34, -83.06, -5, 0),
     65: (35.23, -80.84, -5, 0), 66: (34.04, -118.27, -8, 0)}
ARENA = {1610612700 + k: v for k, v in L.items()}
ORL = (28.34, -81.56, -5, 0)

def miles(a, b):
    la1, lo1, la2, lo2 = map(np.radians, (a[0], a[1], b[0], b[1]))
    h = np.sin((la2-la1)/2)**2 + np.cos(la1)*np.cos(la2)*np.sin((lo2-lo1)/2)**2
    return 7918*np.arcsin(np.sqrt(h))

FF = ['offensiveRating', 'defensiveRating', 'netRating', 'pace', 'effectiveFieldGoalPercentage', 'teamTurnoverPercentage',
      'offensiveReboundPercentage', 'freeThrowAttemptRate', 'opponentEffectiveFieldGoalPercentage',
      'opponentTurnoverPercentage', 'opponentOffensiveReboundPercentage', 'opponentFreeThrowAttemptRate']
STY = ['bench', 'lead', 'q4diff', 'r3', 'ftr', 'opp3', 'tov', 'paint']

class Team:
    def __init__(s):
        s.elo = 1500.0; s.season = None
        s.cur = []          # this season's game records
        s.dates = []        # all game dates (this season)
        s.ew = {}           # ewma across seasons: key -> (num, den)
        s.recent = deque(maxlen=10)  # last 10 games: {pid: (min, pts, gs)}
        s.last_net = np.nan; s.last_min = {}; s.seen = set(); s.loc = None
        s.close = []

T = defaultdict(Team)
# player state: decayed sums
PS = {}             # pid -> dict
DEBUT = {}
PTEAM = {}
league = {'gsm': .4, 'n': 0}

def ew_add(t, k, v, hl):
    if v is None or not np.isfinite(v): return
    n, d = t.ew.get(k, (0.0, 0.0)); dec = .5**(1/hl)
    t.ew[k] = (n*dec+v, d*dec+1)

def ew_get(t, k, shrink=0.0, prior=0.0):
    n, d = t.ew.get(k, (0.0, 0.0))
    return (n+shrink*prior)/(d+shrink) if d+shrink else np.nan

def mean(xs):
    xs = [x for x in xs if x is not None and np.isfinite(x)]
    return sum(xs)/len(xs) if xs else np.nan

PRIOR = {'gs': .25, 'pm': -.05, 'net': -.05*48, 'pie': .07}

def rating(pid, k, K=200.0):
    s = PS.get(pid)
    pr = PRIOR[k]
    if s is None: return pr
    return (s[k]+K*pr)/(s['m']+K)

def team_feats(tid, day, season, loc, inj_today):
    t = T[tid]; f = {}
    if t.season != season:
        if t.season is not None:
            t.elo = .75*t.elo + .25*1500
            t.last_net = mean([r['netRating'] for r in t.cur])
            m = defaultdict(float)
            for r in t.cur:
                for pid, x in r['pl'].items(): m[pid] += x[0]
            t.last_min = dict(m)
            for k, (n, d) in list(t.ew.items()):  # carry 50% of weight into new season
                t.ew[k] = (n*.5, d*.5)
        t.season = season; t.cur = []; t.dates = []; t.seen = set(); t.loc = None; t.close = []
    f['elo'] = t.elo
    n = len(t.cur)
    f['margin10'] = mean([r['margin'] for r in t.cur[-10:]]) if n else 0.0
    rest = (day - t.dates[-1]).days - 1 if t.dates else 3
    f['rest'] = min(rest, 4); f['b2b'] = int(rest == 0)
    # g1
    for k in FF:
        f['r10_'+k] = mean([r[k] for r in t.cur[-10:]]) if n else np.nan
        f['ew_'+k] = ew_get(t, k)
        f['sea_'+k] = mean([r[k] for r in t.cur]) if n else np.nan
    for hl in (5, 10, 20, 40):
        f[f'adj{hl}'] = ew_get(t, f'adj{hl}', 3.0, 0.0)
        f[f'net{hl}'] = ew_get(t, f'net{hl}', 3.0, 0.0)
        f[f'mar{hl}'] = ew_get(t, f'mar{hl}', 3.0, 0.0)
        f[f'adjm{hl}'] = ew_get(t, f'adjm{hl}', 3.0, 0.0)
    # g2
    back = [(day - d).days for d in t.dates[-8:]]
    f['g_last4'] = sum(1 for x in back if x <= 3)
    f['g_last7'] = sum(1 for x in back if x <= 6)
    f['three_in4'] = int(f['g_last4'] >= 2)
    f['four_in6'] = int(sum(1 for x in back if x <= 5) >= 3)
    prev = t.loc if t.loc is not None else ARENA[tid]
    f['travel'] = miles(prev, loc); f['tzshift'] = loc[2] - prev[2]; f['tzabs'] = abs(f['tzshift'])
    f['travel7'] = f['travel'] + sum(r['travel'] for r, d in zip(t.cur[-4:], t.dates[-4:]) if (day-d).days <= 6)
    home_loc = ARENA[tid]
    f['alt_visit'] = int(loc[3] == 1 and home_loc[3] == 0)
    f['road_trip'] = 0
    for r in reversed(t.cur):
        if r['home']: break
        f['road_trip'] += 1
    # g3 / g4: pool = appeared in team's last 10 games and has not since played for another team
    agg = {}
    for gm in t.recent:
        for pid, (m, pts, gs) in gm.items():
            if PTEAM.get(pid) != tid: continue
            a = agg.setdefault(pid, [0, 0, 0, 0]); a[0] += m; a[1] += pts; a[2] += gs; a[3] += 1
    last3 = set()
    for gm in list(t.recent)[-3:]: last3 |= set(gm)
    pool = {}
    for pid, a in agg.items():
        s = PS[pid]
        em = s['emn']/s['emd']                      # recent minutes when playing
        pool[pid] = (em, a[1]/a[3], a[2]/a[3], a[3]/max(len(t.recent), 1))
    st = {pid: inj_today.get(pid) for pid in pool}
    avail = [pid for pid in pool if st[pid] not in ('Out', 'Doubtful')]
    def strength(ids, k, K=200.0, byshare=False):
        if not ids: return np.nan
        wts = np.array([pool[i][0]*(pool[i][3] if byshare else 1) for i in ids])
        rs = np.array([rating(i, k, K) for i in ids])
        # fill 240 minutes by rotation priority; unfilled minutes go to replacement level
        order = np.argsort(-wts); left = 240.0; tot = 0.0
        scale = max(1.0, 1.0)
        for j in order:
            mm = min(wts[j]*scale, left); tot += mm*rs[j]; left -= mm
            if left <= 0: break
        tot += left*PRIOR[k]
        return tot/48 if k in ('pm', 'net') else tot
    def top(ids, k):  # share-weighted mean rating, no 240 fill
        if not ids: return np.nan
        w = np.array([pool[i][0]*pool[i][3] for i in ids])
        return float(np.dot(w, [rating(i, k) for i in ids])/w.sum())*240 if w.sum() else np.nan
    for k in ('gs', 'pm', 'pie', 'net'):
        f['av_'+k] = strength(avail, k)
        f['full_'+k] = strength(list(pool), k)
        f['share_'+k] = strength(avail, k, byshare=True)
        f['wm_'+k] = top(avail, k)
    f['av_pm_K1000'] = strength(avail, 'pm', 1000)
    f['av_gs_K50'] = strength(avail, 'gs', 50)
    for k in ('gs', 'pm', 'pie', 'net'):
        f['miss_'+k] = f['full_'+k] - f['av_'+k]
    W_ = {'Out': 1.0, 'Doubtful': .8, 'Questionable': .4, 'Probable': .05}
    for s_ in ('Out', 'Doubtful', 'Questionable'):
        f['n_'+s_] = sum(1 for i in pool if st[i] == s_)
    f['inj_min'] = sum(W_.get(st[i], 0)*pool[i][0]*pool[i][3] for i in pool)
    f['inj_pts'] = sum(W_.get(st[i], 0)*pool[i][1]*pool[i][3] for i in pool)
    f['inj_gs'] = sum(W_.get(st[i], 0)*pool[i][2]*pool[i][3] for i in pool)
    f['inj_q_min'] = sum(pool[i][0]*pool[i][3] for i in pool if st[i] == 'Questionable')
    f['inj_top'] = sum(1 for i in sorted(pool, key=lambda i: -pool[i][1])[:3] if st[i] in ('Out', 'Doubtful'))
    # g5
    f['prior_net'] = 0.6*t.last_net if np.isfinite(t.last_net) else 0.0
    early = max(0.0, 1 - n/25)
    f['prior_net_early'] = f['prior_net']*early
    f['early'] = early
    wm = {i: pool[i][0]*pool[i][3] for i in pool}; tw = sum(wm.values())
    if tw:
        ages = [((day - BIRTH[i]).days/365.25, wm[i]) for i in avail if i in BIRTH and pd.notna(BIRTH[i])]
        f['age'] = sum(a*w for a, w in ages)/sum(w for _, w in ages) if ages else np.nan
        f['rookie'] = sum(wm[i] for i in pool if (FROM.get(i) == season) or DEBUT.get(i) == season)/tw
        f['newshare'] = sum(wm[i] for i in pool if t.last_min and i not in t.last_min)/tw if t.last_min else np.nan
    else:
        f['age'] = f['rookie'] = f['newshare'] = np.nan
    lm = sum(t.last_min.values())
    f['continuity'] = sum(v for i, v in t.last_min.items() if PTEAM.get(i) == tid)/lm if lm else np.nan
    f['cont_early'] = f['continuity']*early if lm else np.nan
    # g6
    for k in STY:
        f['sty_'+k] = mean([r[k] for r in t.cur]) if n else np.nan
        f['sty10_'+k] = mean([r[k] for r in t.cur[-10:]]) if n else np.nan
    f['close_wp'] = (sum(t.close)+2)/(len(t.close)+4)
    f['winpct'] = (sum(r['margin'] > 0 for r in t.cur)+4)/(n+8)
    f['games'] = n
    return f

rows = []
for day, dg in g.groupby('day', sort=True):
    games = list(dg.itertuples(index=False))
    season = games[0].season
    inj_today = INJ.get(day, {})
    bubble = pd.Timestamp('2020-07-01') < day < pd.Timestamp('2020-10-15')
    pre = []
    for r in games:
        h, a = int(r.hometeamId), int(r.awayteamId)
        loc = ORL if bubble else ARENA[h]
        fh = team_feats(h, day, season, loc, inj_today); fa = team_feats(a, day, season, loc, inj_today)
        y = int(r.homeScore > r.awayScore)
        row = {'gameId': r.gameId, 'season': season, 'day': day, 'y': y, 'neutral': int(bubble),
               'has_inj': int(day in INJ)}
        for k in fh:
            row['h_'+k] = fh[k]; row['a_'+k] = fa[k]
        rows.append(row)
        pre.append((r, h, a, loc, fh, fa, y))
    # ---- update after the whole day
    for r, h, a, loc, fh, fa, y in pre:
        adv = 0 if bubble else 65
        eh = 1/(1+10**(-(T[h].elo+adv-T[a].elo)/400))
        d = 20*(y-eh)
        T[h].elo += d; T[a].elo -= d
        for tid, opp, fo, fm, ish in ((h, a, fa, fh, True), (a, h, fh, fa, False)):
            t = T[tid]
            e = tb.get((r.gameId, tid), {}); oe = tb.get((r.gameId, opp), {})
            margin = float(r.homeScore - r.awayScore) * (1 if ish else -1)
            rec = {k: e.get(k, np.nan) for k in FF}
            rec['margin'] = margin; rec['home'] = ish; rec['travel'] = fm['travel']
            fga = e.get('fieldGoalsAttempted') or np.nan
            rec.update(bench=e.get('benchPoints', np.nan), lead=e.get('biggestLead', np.nan),
                       q4diff=e.get('q4Points', np.nan)-oe.get('q4Points', np.nan),
                       r3=e.get('threePointersAttempted', np.nan)/fga, ftr=e.get('freeThrowsAttempted', np.nan)/fga,
                       opp3=oe.get('threePointersPercentage', np.nan), tov=e.get('teamTurnoverPercentage', np.nan),
                       paint=e.get('pointsInThePaint', np.nan))
            rec['pl'] = {x.personId: (x.numMinutes, x.points, x.gs) for x in prow[r.gameId] if x.tid == tid}
            net = e.get('netRating', np.nan)
            for k in FF: ew_add(t, k, rec[k], 10)
            for hl in (5, 10, 20, 40):
                ew_add(t, f'net{hl}', net, hl)
                ew_add(t, f'adj{hl}', net + fo[f'adj{hl}'] - (0 if bubble else (3.0 if ish else -3.0)), hl)
                ew_add(t, f'mar{hl}', margin, hl)
                ew_add(t, f'adjm{hl}', margin + fo[f'adjm{hl}'] - (0 if bubble else (3.0 if ish else -3.0)), hl)
            t.cur.append(rec); t.dates.append(day); t.loc = loc; t.recent.append(rec['pl'])
            if abs(margin) <= 5: t.close.append(int(margin > 0))
    for r, h, a, loc, fh, fa, y in pre:
        for x in prow[r.gameId]:
            s = PS.get(x.personId)
            if s is None:
                s = PS[x.personId] = dict(m=0.0, gs=0.0, pm=0.0, net=0.0, pie=0.0, emn=0.0, emd=0.0)
                DEBUT[x.personId] = season
            dec = .985; mm = x.numMinutes
            s['m'] = s['m']*dec + mm
            s['gs'] = s['gs']*dec + x.gs
            s['pm'] = s['pm']*dec + x.plusMinusPoints*48
            s['net'] = s['net']*dec + x.netRating*mm
            s['pie'] = s['pie']*dec + x.playerImpactEstimate*mm
            s['emn'] = s['emn']*.8 + mm; s['emd'] = s['emd']*.8 + 1
            PTEAM[x.personId] = int(x.tid)

df = pd.DataFrame(rows)
df.to_parquet(W + 'feat.parquet')
print(df.shape, time.time()-t0)
print('inj coverage', df.groupby('season').has_inj.mean().round(3).to_dict())
