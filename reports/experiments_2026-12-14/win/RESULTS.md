# Home-win feature experiments

## Protocol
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

## Every single-group step (delta vs B1; B1 delta vs B0)

| step | n | A ll | A acc | A Brier | B ll | B acc | B Brier | mean ll | C | delta ll A / B |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 elo | 1 | 0.6159 | 0.642 | 0.2145 | 0.6179 | 0.653 | 0.2150 | 0.6169 | 1.0 |  |
| B1 elo+margin10+rest+b2b+neutral | 5 | 0.6107 | 0.650 | 0.2118 | 0.6084 | 0.666 | 0.2108 | 0.6096 | 1.0 | -0.0052 / -0.0095 |
| B1+g1:r10_all | 17 | 0.6095 | 0.649 | 0.2112 | 0.6079 | 0.670 | 0.2105 | 0.6087 | 1.0 | -0.0013 / -0.0005 |
| B1+g1:ew_all | 17 | 0.6086 | 0.663 | 0.2109 | 0.6039 | 0.681 | 0.2087 | 0.6062 | 0.01 | -0.0022 / -0.0046 |
| B1+g1:sea_all | 17 | 0.6096 | 0.653 | 0.2112 | 0.6083 | 0.662 | 0.2109 | 0.6090 | 0.01 | -0.0011 / -0.0001 |
| B1+g1:r10_net | 6 | 0.6108 | 0.649 | 0.2118 | 0.6082 | 0.666 | 0.2107 | 0.6095 | 1.0 | +0.0001 / -0.0002 |
| B1+g1:ew_net | 6 | 0.6097 | 0.654 | 0.2114 | 0.6044 | 0.672 | 0.2090 | 0.6070 | 1.0 | -0.0010 / -0.0041 |
| B1+g1:sea_net | 6 | 0.6101 | 0.651 | 0.2115 | 0.6076 | 0.657 | 0.2106 | 0.6089 | 1.0 | -0.0007 / -0.0008 |
| B1+g1:net_hl5 | 6 | 0.6102 | 0.653 | 0.2116 | 0.6051 | 0.674 | 0.2092 | 0.6077 | 1.0 | -0.0005 / -0.0033 |
| B1+g1:net_hl10 | 6 | 0.6098 | 0.654 | 0.2114 | 0.6040 | 0.676 | 0.2088 | 0.6069 | 1.0 | -0.0009 / -0.0044 |
| B1+g1:net_hl20 | 6 | 0.6095 | 0.650 | 0.2112 | 0.6047 | 0.673 | 0.2092 | 0.6071 | 0.03 | -0.0013 / -0.0037 |
| B1+g1:net_hl40 | 6 | 0.6098 | 0.650 | 0.2114 | 0.6063 | 0.664 | 0.2098 | 0.6081 | 0.03 | -0.0009 / -0.0021 |
| B1+g1:mar_hl5 | 6 | 0.6099 | 0.650 | 0.2115 | 0.6055 | 0.672 | 0.2094 | 0.6077 | 1.0 | -0.0009 / -0.0029 |
| B1+g1:mar_hl10 | 6 | 0.6090 | 0.656 | 0.2111 | 0.6044 | 0.677 | 0.2090 | 0.6067 | 1.0 | -0.0017 / -0.0040 |
| B1+g1:mar_hl20 | 6 | 0.6085 | 0.650 | 0.2108 | 0.6052 | 0.674 | 0.2094 | 0.6069 | 0.03 | -0.0022 / -0.0032 |
| B1+g1:mar_hl40 | 6 | 0.6090 | 0.648 | 0.2110 | 0.6067 | 0.664 | 0.2100 | 0.6079 | 0.03 | -0.0017 / -0.0017 |
| B1+g1:adj_hl5 | 6 | 0.6099 | 0.649 | 0.2116 | 0.6052 | 0.669 | 0.2093 | 0.6076 | 1.0 | -0.0008 / -0.0032 |
| B1+g1:adj_hl10 | 6 | 0.6095 | 0.655 | 0.2113 | 0.6043 | 0.670 | 0.2090 | 0.6069 | 0.3 | -0.0013 / -0.0041 |
| B1+g1:adj_hl20 | 6 | 0.6094 | 0.654 | 0.2112 | 0.6049 | 0.667 | 0.2093 | 0.6071 | 0.03 | -0.0014 / -0.0035 |
| B1+g1:adj_hl40 | 6 | 0.6099 | 0.646 | 0.2114 | 0.6063 | 0.666 | 0.2099 | 0.6081 | 0.01 | -0.0009 / -0.0021 |
| B1+g1:adjm_hl5 | 6 | 0.6096 | 0.648 | 0.2114 | 0.6055 | 0.667 | 0.2095 | 0.6075 | 0.1 | -0.0012 / -0.0029 |
| B1+g1:adjm_hl10 | 6 | 0.6086 | 0.655 | 0.2110 | 0.6046 | 0.673 | 0.2092 | 0.6066 | 1.0 | -0.0021 / -0.0038 |
| B1+g1:adjm_hl20 | 6 | 0.6083 | 0.654 | 0.2108 | 0.6052 | 0.672 | 0.2095 | 0.6068 | 0.03 | -0.0024 / -0.0032 |
| B1+g1:adjm_hl40 | 6 | 0.6091 | 0.648 | 0.2111 | 0.6066 | 0.666 | 0.2100 | 0.6078 | 0.01 | -0.0017 / -0.0018 |
| B1+g1:adj_all | 9 | 0.6100 | 0.650 | 0.2115 | 0.6041 | 0.670 | 0.2089 | 0.6071 | 0.003 | -0.0008 / -0.0043 |
| B1+g1:adj_ew_ff | 18 | 0.6082 | 0.657 | 0.2107 | 0.6038 | 0.677 | 0.2088 | 0.6060 | 0.01 | -0.0025 / -0.0046 |
| B1+g2:dens | 9 | 0.6112 | 0.649 | 0.2119 | 0.6093 | 0.663 | 0.2111 | 0.6102 | 0.03 | +0.0004 / +0.0009 |
| B1+g2:travel | 10 | 0.6110 | 0.651 | 0.2119 | 0.6087 | 0.663 | 0.2109 | 0.6098 | 1.0 | +0.0002 / +0.0002 |
| B1+g2:alt | 6 | 0.6108 | 0.649 | 0.2118 | 0.6084 | 0.665 | 0.2108 | 0.6096 | 1.0 | +0.0000 / -0.0000 |
| B1+g2:three4_alt | 7 | 0.6106 | 0.649 | 0.2117 | 0.6086 | 0.664 | 0.2110 | 0.6096 | 1.0 | -0.0001 / +0.0002 |
| B1+g2:all | 15 | 0.6112 | 0.649 | 0.2119 | 0.6094 | 0.665 | 0.2112 | 0.6103 | 1.0 | +0.0005 / +0.0010 |
| B1+g3:av_gs | 6 | 0.6028 | 0.657 | 0.2085 | 0.6054 | 0.666 | 0.2093 | 0.6041 | 0.01 | -0.0079 / -0.0030 |
| B1+g3:av_pm | 6 | 0.6057 | 0.650 | 0.2097 | 0.6018 | 0.675 | 0.2079 | 0.6037 | 1.0 | -0.0051 / -0.0066 |
| B1+g3:av_pie | 6 | 0.6012 | 0.655 | 0.2078 | 0.6040 | 0.672 | 0.2088 | 0.6026 | 1.0 | -0.0095 / -0.0044 |
| B1+g3:av_net | 6 | 0.6058 | 0.652 | 0.2097 | 0.6012 | 0.680 | 0.2077 | 0.6035 | 1.0 | -0.0050 / -0.0072 |
| B1+g3:full_gs | 6 | 0.6075 | 0.649 | 0.2103 | 0.6133 | 0.664 | 0.2127 | 0.6104 | 1.0 | -0.0033 / +0.0049 |
| B1+g3:full_pm | 6 | 0.6089 | 0.650 | 0.2110 | 0.6047 | 0.666 | 0.2092 | 0.6068 | 0.03 | -0.0019 / -0.0038 |
| B1+g3:full_pie | 6 | 0.6067 | 0.658 | 0.2100 | 0.6124 | 0.664 | 0.2123 | 0.6095 | 1.0 | -0.0041 / +0.0040 |
| B1+g3:full_net | 6 | 0.6091 | 0.650 | 0.2111 | 0.6044 | 0.670 | 0.2091 | 0.6068 | 0.1 | -0.0016 / -0.0040 |
| B1+g3:share_gs | 6 | 0.6040 | 0.654 | 0.2090 | 0.6025 | 0.668 | 0.2082 | 0.6032 | 0.01 | -0.0067 / -0.0059 |
| B1+g3:share_pm | 6 | 0.6080 | 0.654 | 0.2106 | 0.6037 | 0.681 | 0.2086 | 0.6059 | 0.03 | -0.0027 / -0.0047 |
| B1+g3:share_pie | 6 | 0.6022 | 0.654 | 0.2082 | 0.6021 | 0.677 | 0.2081 | 0.6022 | 1.0 | -0.0085 / -0.0064 |
| B1+g3:share_net | 6 | 0.6073 | 0.653 | 0.2103 | 0.6025 | 0.684 | 0.2081 | 0.6049 | 0.1 | -0.0034 / -0.0059 |
| B1+g3:wm_gs | 6 | 0.6053 | 0.659 | 0.2095 | 0.6025 | 0.670 | 0.2082 | 0.6039 | 0.01 | -0.0055 / -0.0059 |
| B1+g3:wm_pm | 6 | 0.6070 | 0.657 | 0.2102 | 0.6016 | 0.684 | 0.2077 | 0.6043 | 1.0 | -0.0038 / -0.0068 |
| B1+g3:wm_pie | 6 | 0.6036 | 0.658 | 0.2087 | 0.6019 | 0.675 | 0.2081 | 0.6028 | 0.1 | -0.0072 / -0.0065 |
| B1+g3:wm_net | 6 | 0.6071 | 0.650 | 0.2102 | 0.6012 | 0.685 | 0.2076 | 0.6042 | 1.0 | -0.0036 / -0.0072 |
| B1+g3:av_pm_K1000 | 6 | 0.6067 | 0.651 | 0.2101 | 0.6039 | 0.675 | 0.2087 | 0.6053 | 1.0 | -0.0040 / -0.0045 |
| B1+g3:av_gs_K50 | 6 | 0.6031 | 0.659 | 0.2086 | 0.6058 | 0.669 | 0.2095 | 0.6044 | 0.01 | -0.0076 / -0.0027 |
| B1+g3:av_all | 9 | 0.5998 | 0.661 | 0.2072 | 0.6008 | 0.675 | 0.2074 | 0.6003 | 1.0 | -0.0110 / -0.0076 |
| B1+g3:av_gs_pm | 7 | 0.6004 | 0.667 | 0.2075 | 0.6021 | 0.679 | 0.2079 | 0.6012 | 1.0 | -0.0104 / -0.0063 |
| B1+g3:av_full_gs_pm | 9 | 0.5996 | 0.664 | 0.2072 | 0.5985 | 0.683 | 0.2065 | 0.5991 | 0.3 | -0.0111 / -0.0099 |
| B1+g3:share_av_pm | 9 | 0.6016 | 0.663 | 0.2080 | 0.6004 | 0.677 | 0.2072 | 0.6010 | 0.01 | -0.0091 / -0.0080 |
| B1+g4:counts | 8 | 0.6090 | 0.647 | 0.2111 | 0.6060 | 0.666 | 0.2099 | 0.6075 | 1.0 | -0.0018 / -0.0025 |
| B1+g4:prod | 8 | 0.6094 | 0.654 | 0.2113 | 0.6014 | 0.669 | 0.2078 | 0.6054 | 0.03 | -0.0013 / -0.0070 |
| B1+g4:miss | 9 | 0.6062 | 0.655 | 0.2099 | 0.6003 | 0.675 | 0.2074 | 0.6033 | 0.01 | -0.0045 / -0.0081 |
| B1+g4:gs_top | 7 | 0.6091 | 0.654 | 0.2112 | 0.6013 | 0.674 | 0.2078 | 0.6052 | 1.0 | -0.0016 / -0.0071 |
| B1+g4:q | 7 | 0.6110 | 0.650 | 0.2120 | 0.6017 | 0.665 | 0.2080 | 0.6063 | 1.0 | +0.0002 / -0.0067 |
| B1+g4:all | 15 | 0.6104 | 0.651 | 0.2118 | 0.5998 | 0.677 | 0.2072 | 0.6051 | 0.03 | -0.0004 / -0.0086 |
| B1+g5:prior | 7 | 0.6107 | 0.651 | 0.2118 | 0.6085 | 0.666 | 0.2109 | 0.6096 | 1.0 | -0.0001 / +0.0001 |
| B1+g5:cont | 8 | 0.6107 | 0.645 | 0.2118 | 0.6056 | 0.666 | 0.2096 | 0.6081 | 1.0 | -0.0000 / -0.0028 |
| B1+g5:age | 7 | 0.6100 | 0.652 | 0.2115 | 0.6067 | 0.657 | 0.2101 | 0.6083 | 1.0 | -0.0007 / -0.0017 |
| B1+g5:all | 12 | 0.6094 | 0.646 | 0.2113 | 0.6048 | 0.659 | 0.2093 | 0.6071 | 1.0 | -0.0014 / -0.0036 |
| B1+g6:season | 13 | 0.6096 | 0.656 | 0.2112 | 0.6063 | 0.668 | 0.2100 | 0.6080 | 1.0 | -0.0011 / -0.0021 |
| B1+g6:r10 | 13 | 0.6094 | 0.651 | 0.2110 | 0.6051 | 0.660 | 0.2094 | 0.6073 | 1.0 | -0.0013 / -0.0033 |
| B1+g6:luck | 9 | 0.6070 | 0.660 | 0.2100 | 0.6032 | 0.662 | 0.2087 | 0.6051 | 0.3 | -0.0038 / -0.0052 |
| B1+g6:winpct | 6 | 0.6105 | 0.649 | 0.2117 | 0.6082 | 0.662 | 0.2108 | 0.6094 | 1.0 | -0.0002 / -0.0002 |
| B1+g6:ftr_r3 | 7 | 0.6104 | 0.654 | 0.2116 | 0.6099 | 0.662 | 0.2115 | 0.6102 | 1.0 | -0.0004 / +0.0015 |
| B1+g6:all | 15 | 0.6071 | 0.652 | 0.2101 | 0.6047 | 0.664 | 0.2092 | 0.6059 | 1.0 | -0.0036 / -0.0037 |

## Best variant per group alone, paired bootstrap vs B1

- BEST g1 adj_ew_ff boot -0.0036 [-0.0065,-0.0007]
- BEST g2 alt boot +0.0000 [-0.0004,+0.0004]
- BEST g3 av_full_gs_pm boot -0.0105 [-0.0162,-0.0050]
- BEST g4 miss boot -0.0063 [-0.0097,-0.0027]
- BEST g5 all boot -0.0025 [-0.0049,-0.0001]
- BEST g6 luck boot -0.0045 [-0.0073,-0.0018]

## Cumulative (delta vs previous kept step, bootstrap vs previous)

| step | n | A ll | A acc | A Brier | B ll | B acc | B Brier | mean ll | C | delta ll A / B |
|---|---|---|---|---|---|---|---|---|---|---| bootstrap |
| CUM +g1:adj_ew_ff (kept) | 18 | 0.6082 | 0.657 | 0.2107 | 0.6038 | 0.677 | 0.2088 | 0.6060 | 0.01 | -0.0025 / -0.0046 | boot -0.0036 [-0.0065,-0.0007]
| CUM +g2:alt (kept) | 19 | 0.6082 | 0.659 | 0.2107 | 0.6038 | 0.673 | 0.2088 | 0.6060 | 0.01 | -0.0000 / -0.0000 | boot -0.0000 [-0.0004,+0.0003]
| CUM +g3:av_full_gs_pm (kept) | 23 | 0.5983 | 0.663 | 0.2066 | 0.5980 | 0.687 | 0.2063 | 0.5982 | 0.1 | -0.0099 / -0.0058 | boot -0.0078 [-0.0126,-0.0032]
| CUM +g4:q (kept) | 25 | 0.5991 | 0.662 | 0.2070 | 0.5964 | 0.684 | 0.2058 | 0.5978 | 0.3 | +0.0008 / -0.0016 | boot -0.0004 [-0.0018,+0.0010]
| CUM +g5:all (kept) | 32 | 0.5995 | 0.663 | 0.2073 | 0.5922 | 0.688 | 0.2040 | 0.5958 | 0.1 | +0.0004 / -0.0042 | boot -0.0019 [-0.0037,-0.0002]
| CUM +g6:luck (kept) | 36 | 0.5980 | 0.664 | 0.2066 | 0.5904 | 0.685 | 0.2033 | 0.5942 | 1.0 | -0.0015 / -0.0018 | boot -0.0016 [-0.0030,-0.0002]

## Greedy backward deletion from the cumulative set (mean ll, columns left)
Stopped by the 590 s time limit after 9 deletions, so it had not converged. Forward search from B1 did not run.

- del adj20 0.59381 35
- del ew_pace 0.59354 34
- del inj_top 0.59337 33
- del ew_opponentOffensiveReboundPercentage 0.5932 32
- del age 0.59307 31
- del full_pm 0.593 30
- del continuity 0.59295 29
- del alt_visit 0.59293 28
- del sty_opp3 0.5929 27

## Candidate sets
```
cumulative 36 0.5980 | 0.664 | 0.2066 | 0.5904 | 0.685 | 0.2033 | 0.5942 | 1.0 boot vs B1 -0.0154 [-0.0216,-0.0094]
greedy_del 27 0.5976 | 0.663 | 0.2064 | 0.5880 | 0.690 | 0.2023 | 0.5928 | 1.0 boot vs B1 -0.0168 [-0.0227,-0.0111]
compact_A 13 0.5977 | 0.675 | 0.2064 | 0.5952 | 0.682 | 0.2052 | 0.5965 | 1.0 boot vs B1 -0.0131 [-0.0191,-0.0074]
compact_B 14 0.5983 | 0.668 | 0.2067 | 0.5926 | 0.689 | 0.2040 | 0.5954 | 0.3 boot vs B1 -0.0142 [-0.0201,-0.0086]
compact_C 10 0.5984 | 0.667 | 0.2067 | 0.5979 | 0.676 | 0.2063 | 0.5982 | 0.3 boot vs B1 -0.0114 [-0.0173,-0.0057]
```

## g7 training window and recency weighting (final set)

| setting | A ll | A acc | A Brier | B ll | B acc | B Brier | mean ll | C |
|---|---|---|---|---|---|---|---|---|
| start 2010 hl None | 0.5976 | 0.663 | 0.2064 | 0.5880 | 0.690 | 0.2023 | 0.5928 | 1.0 |
| start 2010 hl 1 | 0.5992 | 0.665 | 0.2067 | 0.5871 | 0.685 | 0.2019 | 0.5931 | 0.1 |
| start 2010 hl 2 | 0.5975 | 0.670 | 0.2060 | 0.5856 | 0.684 | 0.2013 | 0.5916 | 0.3 |
| start 2010 hl 4 | 0.5970 | 0.671 | 0.2059 | 0.5861 | 0.687 | 0.2014 | 0.5915 | 1.0 |
| start 2015 hl None | 0.5974 | 0.672 | 0.2060 | 0.5876 | 0.680 | 0.2020 | 0.5925 | 1.0 |
| start 2015 hl 1 | 0.5993 | 0.664 | 0.2067 | 0.5872 | 0.685 | 0.2019 | 0.5932 | 0.1 |
| start 2015 hl 2 | 0.5979 | 0.667 | 0.2062 | 0.5856 | 0.684 | 0.2013 | 0.5917 | 1.0 |
| start 2015 hl 4 | 0.5973 | 0.672 | 0.2059 | 0.5860 | 0.681 | 0.2014 | 0.5916 | 1.0 |
| start 2019 hl None | 0.5982 | 0.668 | 0.2063 | 0.5851 | 0.684 | 0.2011 | 0.5917 | 1.0 |
| start 2019 hl 1 | 0.5997 | 0.667 | 0.2069 | 0.5873 | 0.687 | 0.2020 | 0.5935 | 0.1 |
| start 2019 hl 2 | 0.5991 | 0.668 | 0.2067 | 0.5856 | 0.687 | 0.2013 | 0.5923 | 0.3 |
| start 2019 hl 4 | 0.5986 | 0.669 | 0.2065 | 0.5851 | 0.688 | 0.2011 | 0.5919 | 1.0 |

Used: start 2010, half-life 4 seasons (mean 0.5915 vs 0.5928, a very small gain; 1 season half-life is worse).

## g8 LightGBM and blend (comparison only)

| setting | A ll | A acc | A Brier | B ll | B acc | B Brier | mean ll | C |
|---|---|---|---|---|---|---|---|---|
| lightgbm | 0.6050 | 0.663 | 0.2091 | 0.5998 | 0.679 | 0.2065 | 0.6024 | leaves4 n600 |
| blend | 0.5981 | 0.668 | 0.2063 | 0.5887 | 0.689 | 0.2023 | 0.5934 | lgb weight 0.25 |
| blend | 0.5999 | 0.667 | 0.2070 | 0.5918 | 0.685 | 0.2035 | 0.5958 | lgb weight 0.5 |
| blend | 0.6022 | 0.665 | 0.2079 | 0.5955 | 0.677 | 0.2048 | 0.5988 | lgb weight 0.75 |
- BOOT final LR vs B1 -0.0168 [-0.0227,-0.0111]
- BOOT lgb vs final LR +0.0096 [+0.0058,+0.0131]

## Ablation of final set (change in mean ll when the family is removed; positive = family helps)

- without elo/form (4 cols): +0.0069 [+0.0043,+0.0095]
- without roster strength (3 cols): +0.0089 [+0.0042,+0.0136]
- without injury (1 cols): +0.0006 [-0.0006,+0.0018]
- without team eff (10 cols): +0.0010 [-0.0002,+0.0021]
- without style/luck (3 cols): +0.0016 [+0.0002,+0.0030]
- without priors (5 cols): +0.0016 [+0.0001,+0.0032]

## Test 2025, train <= 2024, test, previously inspected by the team

- TEST elo logloss 0.6076 acc 0.676 brier 0.2095
- TEST B1 logloss 0.6004 acc 0.683 brier 0.2066
- TEST final logloss 0.5843 acc 0.689 brier 0.1999

## Recommended feature list (27 columns, logistic regression, C=1.0, train from 2010, half-life 4 seasons)

elo, margin10, rest, b2b, neutral, ew_offensiveRating, ew_defensiveRating, ew_netRating, ew_effectiveFieldGoalPercentage, ew_teamTurnoverPercentage, ew_offensiveReboundPercentage, ew_freeThrowAttemptRate, ew_opponentEffectiveFieldGoalPercentage, ew_opponentTurnoverPercentage, ew_opponentFreeThrowAttemptRate, av_gs, av_pm, full_gs, inj_q_min, prior_net, prior_net_early, cont_early, newshare, rookie, sty10_opp3, close_wp, winpct

Small alternative (13 columns, mean ll 0.5965): elo, margin10, rest, b2b, neutral, av_gs, av_pm, full_gs, full_pm, sty_opp3, sty10_opp3, close_wp, winpct.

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
