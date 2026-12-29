from ev import *
import json
FF = ['offensiveRating', 'defensiveRating', 'netRating', 'pace', 'effectiveFieldGoalPercentage', 'teamTurnoverPercentage',
      'offensiveReboundPercentage', 'freeThrowAttemptRate', 'opponentEffectiveFieldGoalPercentage',
      'opponentTurnoverPercentage', 'opponentOffensiveReboundPercentage', 'opponentFreeThrowAttemptRate']
STY = ['bench', 'lead', 'q4diff', 'r3', 'ftr', 'opp3', 'tov', 'paint']
base0 = ['elo']
base1 = ['elo', 'margin10', 'rest', 'b2b', 'neutral']
G = {
 'g1': {**{f'{n}_all': [f'{n}_{k}' for k in FF] for n in ('r10', 'ew', 'sea')},
        **{f'{n}_net': [f'{n}_netRating'] for n in ('r10', 'ew', 'sea')},
        **{f'net_hl{h}': [f'net{h}'] for h in (5, 10, 20, 40)},
        **{f'mar_hl{h}': [f'mar{h}'] for h in (5, 10, 20, 40)},
        **{f'adj_hl{h}': [f'adj{h}'] for h in (5, 10, 20, 40)},
        **{f'adjm_hl{h}': [f'adjm{h}'] for h in (5, 10, 20, 40)},
        'adj_all': ['adj5', 'adj10', 'adj20', 'adj40'], 'adj_ew_ff': ['adj20'] + ['ew_'+k for k in FF]},
 'g2': {'dens': ['g_last4', 'g_last7', 'three_in4', 'four_in6'], 'travel': ['travel', 'travel7', 'tzshift', 'tzabs', 'road_trip'],
        'alt': ['alt_visit'], 'three4_alt': ['three_in4', 'alt_visit'],
        'all': ['g_last4', 'g_last7', 'three_in4', 'four_in6', 'travel', 'travel7', 'tzshift', 'tzabs', 'road_trip', 'alt_visit']},
 'g3': {**{f'{p}_{k}': [f'{p}_{k}'] for p in ('av', 'full', 'share', 'wm') for k in ('gs', 'pm', 'pie', 'net')},
        'av_pm_K1000': ['av_pm_K1000'], 'av_gs_K50': ['av_gs_K50'],
        'av_all': ['av_gs', 'av_pm', 'av_pie', 'av_net'], 'av_gs_pm': ['av_gs', 'av_pm'],
        'av_full_gs_pm': ['av_gs', 'av_pm', 'full_gs', 'full_pm'], 'share_av_pm': ['share_pm', 'av_pm', 'share_gs', 'av_gs']},
 'g4': {'counts': ['n_Out', 'n_Doubtful', 'n_Questionable'], 'prod': ['inj_min', 'inj_pts', 'inj_gs'],
        'miss': ['miss_gs', 'miss_pm', 'miss_pie', 'miss_net'], 'gs_top': ['inj_gs', 'inj_top'], 'q': ['inj_q_min', 'inj_top'],
        'all': ['n_Out', 'n_Doubtful', 'n_Questionable', 'inj_min', 'inj_pts', 'inj_gs', 'inj_q_min', 'inj_top', 'miss_gs', 'miss_pm']},
 'g5': {'prior': ['prior_net', 'prior_net_early'], 'cont': ['continuity', 'cont_early', 'newshare'], 'age': ['age', 'rookie'],
        'all': ['prior_net', 'prior_net_early', 'continuity', 'cont_early', 'newshare', 'age', 'rookie']},
 'g6': {'season': ['sty_'+k for k in STY], 'r10': ['sty10_'+k for k in STY], 'luck': ['sty_opp3', 'sty10_opp3', 'close_wp', 'winpct'],
        'winpct': ['winpct'], 'ftr_r3': ['sty_r3', 'sty_ftr'],
        'all': ['sty_'+k for k in STY] + ['close_wp', 'winpct']},
}
out = []
def log(name, cols, r, delta_ref=None, extra=''):
    d = ''
    if delta_ref:
        d = f'{r["m"][0][0]-delta_ref["m"][0][0]:+.4f} / {r["m"][1][0]-delta_ref["m"][1][0]:+.4f}'
    line = f'| {name} | {len(cols)} | {fmt(r)} | {d} |{extra}'
    out.append(line); print(line, flush=True)

R0 = ev(base0); log('B0 elo', base0, R0)
R1 = ev(base1); log('B1 elo+margin10+rest+b2b+neutral', base1, R1, R0)
chosen = {}
print('--- individual on B1 (all variants)')
indiv = {}
for gn, vs in G.items():
    for vn, cols in vs.items():
        r = ev(base1+cols); indiv[(gn, vn)] = r
        log(f'B1+{gn}:{vn}', base1+cols, r, R1)
    best = min(vs, key=lambda v: indiv[(gn, v)]['mean']); chosen[gn] = best
    d, lo, hi = boot(R1, indiv[(gn, best)])
    print(f'BEST {gn} {best} boot {d:+.4f} [{lo:+.4f},{hi:+.4f}]', flush=True)
    out.append(f'BOOT alone {gn}:{best} delta {d:+.4f} 95% [{lo:+.4f},{hi:+.4f}]')

print('--- cumulative g1..g6 (best variant of each, re-picked given previous groups)')
cur = list(base1); prev = R1; kept = list(base1)
for gn, vs in G.items():
    res = {vn: ev(kept+[c for c in cols if c not in kept]) for vn, cols in vs.items()}
    bv = min(res, key=lambda v: res[v]['mean']); r = res[bv]
    d, lo, hi = boot(prev, r)
    keep = r['mean'] < prev['mean']
    new = kept+[c for c in vs[bv] if c not in kept]
    log(f'CUM +{gn}:{bv} ({"kept" if keep else "dropped"})', new, r, prev, f' boot {d:+.4f} [{lo:+.4f},{hi:+.4f}]')
    if keep: kept, prev = new, r
print('KEPT', len(kept), kept)

print('--- greedy forward/backward over single features from the cumulative set and pool')
pool = sorted({c for vs in G.values() for cols in vs.values() for c in cols} | set(base1))
quick = [.01, .03, .1]
def greedy(start):
    s = list(start); best = ev(s, cs=quick)['mean']
    while True:
        cands = [(ev([x for x in s if x != c], cs=quick)['mean'], 'del', c) for c in s if c != 'elo']
        m, op, c = min(cands)
        if m > best - 0.00002:
            cands = [(ev(s+[c], cs=quick)['mean'], 'add', c) for c in pool if c not in s]
            m, op, c = min(cands)
            if m > best - 0.0002: break
        s = [x for x in s if x != c] if op == 'del' else s+[c]
        best = m; print(op, c, round(m, 5), len(s), flush=True)
    return s
sA = greedy(kept); sB = greedy(base1)
json.dump({'kept': kept, 'greedy_from_cum': sA, 'greedy_from_base': sB}, open(W+'sets.json', 'w'))
for n, s in (('greedy from cumulative', sA), ('greedy from B1', sB)):
    r = ev(s); d, lo, hi = boot(R1, r); log(n, s, r, R1, f' boot vs B1 {d:+.4f} [{lo:+.4f},{hi:+.4f}]'); print(s)
open(W+'steps.txt', 'w').write('\n'.join(out))
