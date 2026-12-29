import sys, random, time, itertools
import numpy as np, pandas as pd
from multiprocessing import Pool
sys.path.insert(0,'/home/pedrofvgomes/Desktop/mestrado/challenge-two/decisions/src')
sys.dont_write_bytecode=True
from decisions import GeneticAlgorithm, Item, Option, Limit, Settings
C='../cache/'
p=pd.read_parquet(C+'player.parquet',columns=['gameId','season','personId','playerteamId','home','numMinutes','points','reboundsTotal','assists','gameDateTimeEst'])
p=p[p.season==2024].copy()
def mins(x):
    x=str(x)
    if ':' in x:
        a,b=x.split(':'); return int(a)+int(b)/60
    try: return float(x)
    except: return 0.0
p['min']=p.numMinutes.fillna('0').map(mins)
pl=pd.read_parquet(C+'players.parquet')
pos={r.personId:('G' if r.guard==1 else 'C' if r.center==1 and r.forward!=1 else 'F') for r in pl.itertuples()}
p['date']=pd.to_datetime(p.gameDateTimeEst,format='mixed',utc=True)
games=p.groupby(['playerteamId','gameId'])['date'].first().reset_index().sort_values('date')
SL={'G':2,'F':2,'C':1}
def instance(team,gid,date):
    hist=games[(games.playerteamId==team)&(games.date<date)].tail(5).gameId
    if len(hist)<5: return None
    roster=p[(p.playerteamId==team)&p.gameId.isin(hist)&(p['min']>0)].personId.unique()
    prev=p[(p.playerteamId==team)&(p.date<date)&p.personId.isin(roster)&(p['min']>0)]
    out=[]
    for pid,d in prev.groupby('personId'):
        d=d.sort_values('date').tail(10)
        m=d['min'].mean(); prod=d.points.mean()+1.2*d.reboundsTotal.mean()+1.5*d.assists.mean()
        av=d.gameId.isin(hist).sum()/5
        if m>0: out.append((str(pid),pos.get(pid,'F'),prod*av/m,av))
    out.sort(key=lambda x:-x[2])
    return out
def options(pl_,rho):
    pid,ps,v,av=pl_
    def val(m): return v*sum(4*(1-rho)**k for k in range(m//4))
    o=[('bench',0.0,0,0,None)]
    o+=[(f'play_{m}',val(m),m,1,None) for m in range(8,37,4)]
    if av>=0.5:
        for m in range(20,37,4):
            for s in SL: o.append((f'start_{s}_{m}',val(m)*(1 if ps==s else 0.8),m,1,s))
    return o
def exact(opts):
    # DP over (minutes/4, players, G, F, C)
    st={(0,0,0,0,0):0.0}
    for o in opts:
        nx={}
        for (mn,n,g,f,c),v in st.items():
            for name,val,m,u,s in o:
                k=(mn+m//4,n+u,g+(s=='G'),f+(s=='F'),c+(s=='C'))
                if k[0]>60 or k[1]>10 or k[2]>2 or k[3]>2 or k[4]>1: continue
                if v+val>nx.get(k,-1): nx[k]=v+val
        st=nx
    return max((v for (mn,n,g,f,c),v in st.items() if mn==60 and n>=8 and (g,f,c)==(2,2,1)),default=None)
def ga(opts,pop,gen,mut,seed):
    items=[Item(str(i),[Option(n,v,({'minutes':m,'players':u,**({'start_'+s:1} if s else {})} if u else {})) for n,v,m,u,s in o]) for i,o in enumerate(opts)]
    lim=[Limit('minutes',240,240),Limit('players',8,10)]+[Limit('start_'+s,c,c) for s,c in SL.items()]
    class Cached(GeneticAlgorithm):
        def fitness(s,c):
            k=tuple(c)
            if k not in s.memo: s.memo[k]=super().fitness(c)
            return s.memo[k]
    Cached.memo={}
    r=Cached(items,lim,Settings(pop,gen,3,2,mut,1000.0,seed)).run()
    return r.objective,r.feasible,r.seconds
CFG={'app 100x300 mut .05':(100,300,.05),'200x300 mut .10':(200,300,.10)}
def work(args):
    opts=args
    best=exact(opts)
    if best is None: return None
    res={}
    for k,(a,b,m) in CFG.items():
        o,f,s=ga(opts,a,b,m,42); res[k]=(max(0,(best-o)/best) if f else None, f, s)
    return res
if __name__=='__main__':
    random.seed(0)
    tg=games[['playerteamId','gameId','date']].sample(400,random_state=0).values.tolist()
    inst=[]
    for t,g,d in tg:
        i=instance(t,g,d)
        if i and len(i)>=9: inst.append(i)
        if len(inst)==20: break
    print('instances',len(inst),'mean players',np.mean([len(i) for i in inst]))
    for rho in (0.0,0.04):
        with Pool(8) as pool: out=[r for r in pool.map(work,[[options(x,rho) for x in i] for i in inst]) if r]
        print('rho',rho,'solvable',len(out))
        for k in CFG:
            gaps=[r[k][0] for r in out if r[k][1]]
            print(f"  {k:22s} feasible {np.mean([r[k][1] for r in out]):.2f} mean gap {100*np.mean(gaps):.2f}% p90 {100*np.percentile(gaps,90):.2f}% max {100*max(gaps):.2f}% optimal(<0.01%) {np.mean(np.array(gaps)<1e-4):.2f} secs {np.mean([r[k][2] for r in out]):.2f}")
