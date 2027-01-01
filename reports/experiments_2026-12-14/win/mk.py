import json,re
from ev import *
log=open(W+'steps.log').read()
kept=eval(re.search(r"KEPT \d+ (\[.*\])",log).group(1))
dels=re.findall(r"^del (\S+)",log,re.M)
B=['elo','margin10','rest','b2b','neutral']
S={'cumulative':kept,'greedy_del':[c for c in kept if c not in dels],
 'compact_A':B+['av_gs','av_pm','full_gs','full_pm','sty_opp3','sty10_opp3','close_wp','winpct'],
 'compact_B':['elo','rest','b2b','neutral','av_gs','av_pm','full_gs','full_pm','ew_netRating','sty10_opp3','winpct','prior_net','prior_net_early','newshare'],
 'compact_C':['elo','rest','b2b','neutral','av_gs','av_pm','full_gs','full_pm','winpct','close_wp']}
json.dump(S,open(W+'sets.json','w'))
for k,v in S.items():
    r=ev(v); d,lo,hi=boot(ev(B),r); print(k,len(v),fmt(r),f'boot vs B1 {d:+.4f} [{lo:+.4f},{hi:+.4f}]')
