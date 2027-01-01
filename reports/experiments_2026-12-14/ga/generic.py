import random, time, sys, numpy as np
from multiprocessing import Pool
exec(open('ga_eval.py').read().split("CFG=")[0])

class Repaired(GeneticAlgorithm):
    """Decisions-service GA plus a basketball-free repair: single-gene moves that shrink the distance outside the limits."""
    def __init__(s,*a):
        super().__init__(*a); s.lim={l.resource:(l.lower,l.upper) for l in s.limits}; s.memo={}
    def fitness(s,c):
        k=tuple(c)
        if k not in s.memo: s.memo[k]=super().fitness(c)
        return s.memo[k]
    def out(s,r,t):
        lo,hi=s.lim[r]
        return (lo-t if lo is not None and t<lo else 0)+(t-hi if hi is not None and t>hi else 0)
    def repair(s,g,steps=40):
        tot={r:0.0 for r in s.lim}
        for it,x in zip(s.items,g):
            for r,u in it.options[x].uses.items():
                if r in tot: tot[r]+=u
        for _ in range(steps):
            d0={r:s.out(r,tot[r]) for r in tot}
            if not any(d0.values()): break
            best=None
            for i,it in enumerate(s.items):
                cur=it.options[g[i]]
                for j,o in enumerate(it.options):
                    if j==g[i]: continue
                    gain=0.0
                    for r in cur.uses.keys()|o.uses.keys():
                        if r in tot: gain+=d0[r]-s.out(r,tot[r]-cur.uses.get(r,0)+o.uses.get(r,0))
                    if gain<0: continue
                    key=(gain>0, o.value-cur.value if gain>0 else s.rng.random(), gain)
                    if best is None or key>best[0]: best=(key,i,j)
            if best is None: break
            _,i,j=best
            for r,u in s.items[i].options[g[i]].uses.items():
                if r in tot: tot[r]-=u
            for r,u in s.items[i].options[j].uses.items():
                if r in tot: tot[r]+=u
            g[i]=j
        return g
    def child(s,pop):
        return s.repair(super().child(pop))

def solve(opts,pop,gen,mut,seed):
    items=[Item(str(i),[Option(n,v,({'minutes':m,'players':u,**({'start_'+sl:1} if sl else {})} if u else {})) for n,v,m,u,sl in o]) for i,o in enumerate(opts)]
    lim=[Limit('minutes',240,240),Limit('players',8,10)]+[Limit('start_'+x,c,c) for x,c in SL.items()]
    r=Repaired(items,lim,Settings(pop,gen,3,2,mut,1000.0,seed)).run()
    return r.objective,r.feasible,r.seconds
CFG={'30x20 mut .10':(30,20,.10)}
def work(opts):
    best=exact(opts)
    return {k:[((best-o)/best,f,t) for o,f,t in (solve(opts,*c,seed) for seed in (42,43,44))] for k,c in CFG.items()}
if __name__=='__main__':
    tg=games[['playerteamId','gameId','date']].sample(400,random_state=0).values.tolist()
    inst=[]
    for t,g,d in tg:
        i=instance(t,g,d)
        if i and len(i)>=9: inst.append(i)
        if len(inst)==16: break
    for rho in (0.04,):
        with Pool(4) as pool: out=pool.map(work,[[options(x,rho) for x in i] for i in inst])
        print('rho',rho,'problems',len(out))
        for k in CFG:
            a=[x for r in out for x in r[k]]; g=[x[0] for x in a if x[1]]
            print(f"  {k:18s} feasible {np.mean([x[1] for x in a]):.3f} mean gap {100*np.mean(g):.2f}% max {100*max(g):.2f}% optimal {np.mean(np.array(g)<1e-4):.2f} secs {np.mean([x[2] for x in a]):.2f}")
