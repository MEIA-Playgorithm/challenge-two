import re,json
log=open('steps.log').read().splitlines()
sets=open('sets.txt').read().strip().splitlines()
final=open('final.txt').read().splitlines()
H='| step | n | A ll | A acc | A Brier | B ll | B acc | B Brier | mean ll | C | delta ll A / B |\n|---|---|---|---|---|---|---|---|---|---|---|'
ind=[l for l in log if re.match(r'\| B[01]',l)]
cum=[l for l in log if l.startswith('| CUM')]
boots=[l for l in log if l.startswith('BEST')]
dels=[l for l in log if re.match(r'(add|del) ',l)]
F=eval(final[1])
def sect(a,b):
    i=next(k for k,l in enumerate(final) if a in l); j=next((k for k,l in enumerate(final) if b and b in l),len(final))
    return final[i+1:j]
H2='| setting | A ll | A acc | A Brier | B ll | B acc | B Brier | mean ll | C |\n|---|---|---|---|---|---|---|---|---|'
defs='''## Protocol
- Data: regular season games, seasons 2010-2025 (season = start year). Season 2026 not used.
- Fold A: train < 2023, validate 2023. Fold B: train < 2024, validate 2024. Selection only by mean validation log loss.
- Season 2025 scored once at the end. It was previously inspected by the team.
- Leakage: all team and player state is read at the start of a calendar day (date of gameDateTimeEst) and updated after all games of that day.
- Model: logistic regression, median impute and standardise fit on train only, C in {.001,.003,.01,.03,.1,.3,1} chosen by mean fold log loss (greedy search used {.01,.03,.1}).
- Every feature is home minus away, except `neutral` (2020 bubble flag).
- Bootstrap: 4000 resamples of game days, both folds pooled, paired difference in log loss (negative = better).

## Exact feature definitions
Base
- elo: start 1500, K=20, home +65 (0 in the 2020 bubble), no margin multiplier; at a new season elo = 0.75*elo + 0.25*1500.
- margin10: mean point margin of last 10 games this season (0 before first game).
- rest: full days off since last game, capped at 4 (3 before first game). b2b: rest == 0.

g1 team efficiency (team_ext columns: offensive/defensive/net rating, pace, eFG%, TOV%, OREB%, FT rate, and the four opponent versions)
- r10_x: mean of last 10 games this season. sea_x: season-to-date mean.
- ew_x: exponentially weighted mean, half-life 10 games, carried across seasons (weights halved at new season).
- netH / marH: weighted net rating / margin with half-life H games, shrunk to 0 with 3 pseudo games.
- adjH / adjmH: same on (game net or margin + opponent's pre-game adjH or adjmH - 3 if home, + 3 if away).

g2 schedule
- g_last4, g_last7: games in previous 3 / 6 days. three_in4, four_in6 flags. road_trip: consecutive previous away games.
- travel: miles from previous game arena (home arena at season start), coordinates hardcoded by franchise. travel7, tzshift, tzabs. alt_visit: low-altitude team playing in Denver or Utah.

g3 roster strength
- pool: players with minutes > 0 in the team's last 10 games (across season boundary) whose latest game was for this team.
- available: pool minus players Out or Doubtful in the latest injury report published before 00:00 ET of game day. full = whole pool.
- expected minutes: exponentially weighted (decay 0.8 per appearance) minutes.
- player rating per minute: sum of stat / sum of minutes, both decayed 0.985 per appearance, shrunk with 200 prior minutes to a replacement value. gs = Hollinger game score (prior 0.25/min), pm = plus-minus per 48 (prior -0.05), net = netRating, pie = playerImpactEstimate (prior 0.07).
- av_k / full_k: fill 240 team minutes in order of expected minutes, sum minutes*rating; unfilled minutes get replacement rating (pm, net divided by 48).
- share_k: same, expected minutes multiplied by share of the last 10 team games played. wm_k: share-weighted mean rating times 240. K50 / K1000: other shrink strengths.

g4 injuries (report statuses, pool players)
- n_Out, n_Doubtful, n_Questionable: counts. inj_min / inj_pts / inj_gs: sum of weight * recent production * share of games played, weights Out 1, Doubtful .8, Questionable .4, Probable .05.
- inj_q_min: minutes*share of Questionable players. inj_top: how many of the 3 top scorers are Out/Doubtful. miss_k = full_k - av_k.

g5 priors
- prior_net: 0.6 * last season mean net rating. prior_net_early: prior_net * max(0, 1 - games/25).
- continuity: share of last season team minutes by players whose latest game is for this team. cont_early: continuity * early weight.
- newshare: share of pool minutes by players who did not play for this team last season.
- age: minutes-weighted age of available pool. rookie: share of pool minutes by players in their first season.

g6 style (season mean sty_, last 10 sty10_): bench points, biggest lead, q4 point difference, 3PA/FGA, FTA/FGA, opponent 3P% (luck), TOV%, paint points. close_wp: (close wins + 2)/(close games + 4), margin <= 5. winpct: (wins + 4)/(games + 8).

Injury data starts Dec 2018: 2010-2017 have no statuses (available = pool), 2018 covers 63% of games, 2019+ about 100%.
'''
o=['# Home-win feature experiments\n',defs,'## Every single-group step (delta vs B1; B1 delta vs B0)\n',H,*ind,'\n## Best variant per group alone, paired bootstrap vs B1\n',*['- '+b for b in boots],
 '\n## Cumulative (delta vs previous kept step, bootstrap vs previous)\n',H+' bootstrap |',*cum,
 '\n## Greedy backward deletion from the cumulative set (mean ll, columns left)\nStopped by the 590 s time limit after 9 deletions, so it had not converged. Forward search from B1 did not run.\n',*['- '+d for d in dels],
 '\n## Candidate sets\n```',*sets,'```','\n## g7 training window and recency weighting (final set)\n',H2,*[l for l in sect('g7 training','g8 lightgbm') if l.startswith('|')],
 '\nUsed: start 2010, half-life 4 seasons (mean 0.5915 vs 0.5928, a very small gain; 1 season half-life is worse).',
 '\n## g8 LightGBM and blend (comparison only)\n',H2,*[l for l in sect('g8 lightgbm','ablation') if l.startswith('|')],*['- '+l for l in final if l.startswith('BOOT')],
 '\n## Ablation of final set (change in mean ll when the family is removed; positive = family helps)\n',*['- '+l for l in sect('ablation of final','test 2025')],
 '\n## Test 2025, train <= 2024, test, previously inspected by the team\n',*['- '+l for l in final if l.startswith('TEST')],
 f'\n## Recommended feature list ({len(F)} columns, logistic regression, C=1.0, train from 2010, half-life 4 seasons)\n', ', '.join(F),
 '\nSmall alternative (13 columns, mean ll 0.5965): elo, margin10, rest, b2b, neutral, av_gs, av_pm, full_gs, full_pm, sty_opp3, sty10_opp3, close_wp, winpct.',
 '''
## What helped
- Player-based roster strength with the injury report (g3) is by far the largest gain: alone -0.0105 vs B1. Availability matters: av_gs -0.0055 vs full_gs +0.0008 (mean ll change), av_pm -0.0058 vs full_pm -0.0029.
- Small but real: four factors in exponential weighting, opponent 3P% luck and win percentage, new-season priors.

## What did not help
- Schedule density, travel, timezone, altitude (g2): zero or slightly worse once rest and b2b are in.
- Last-10 and season-mean windows for efficiency: weaker than exponential weighting.
- Injury counts and missing production (g4): help alone (-0.0063) but add almost nothing after g3 (-0.0004, interval crosses 0).
- Short training window (2015, 2019) and strong recency weighting: no real gain.
- LightGBM: worse than logistic (+0.0096, interval above 0). Blending with it does not help.

## Caveats
- Many variants were compared on the same two folds, so validation log loss and its intervals are optimistic. Test 2025 gain over B1 is -0.0161.
- Greedy deletion not converged; individual columns in the final list are not all proven useful.
- Elo and ratings constants were fixed by hand, not tuned.
''']
s='\n'.join(o).replace('-','-').replace('-','-')
open('RESULTS.md','w').write(s)
