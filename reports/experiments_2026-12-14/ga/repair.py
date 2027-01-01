import random, time, numpy as np
from multiprocessing import Pool
exec(open('ga_eval.py').read().split("CFG=")[0])
def run(opts,pop,gen,mut,seed,repair=True):
    rng=random.Random(seed)
    idx=[{(s,m):k for k,(n,v,m,u,s) in enumerate(o)} for o in opts]
    val=lambda i,key: opts[i][idx[i][key]][1]
    def rep(ch):
        st=[[opts[i][g][4],opts[i][g][2]] for i,g in enumerate(ch)]  # slot, minutes
        n=len(st)
        for slot,c in SL.items():
            cur=[i for i in range(n) if st[i][0]==slot]
            while len(cur)>c:
                i=min(cur,key=lambda i:val(i,(slot,st[i][1]))); cur.remove(i); st[i][0]=None
            while len(cur)<c:
                cand=[i for i in range(n) if st[i][0] is None and (slot,20) in idx[i]]
                if not cand: break
                i=max(cand,key=lambda i:val(i,(slot,20))+rng.random()*0.5*(st[i][1]==0)); st[i]=[slot,max(20,st[i][1]) if (slot,max(20,st[i][1])) in idx[i] else 20]; cur.append(i)
        on=[i for i in range(n) if st[i][1]>0]
        while len(on)>10:
            cand=[i for i in on if st[i][0] is None]; i=min(cand,key=lambda i:val(i,(None,st[i][1]))); st[i][1]=0; on.remove(i)
        while len(on)<8:
            cand=[i for i in range(n) if st[i][1]==0 and (None,8) in idx[i]]
            if not cand: break
            i=max(cand,key=lambda i:val(i,(None,8))); st[i][1]=8; on.append(i)
        total=sum(m for _,m in st)
        while total!=240:
            d=4 if total<240 else -4; best=None
            for i in on:
                s,m=st[i]
                if (s,m+d) not in idx[i]: continue
                delta=val(i,(s,m+d))-val(i,(s,m))
                if best is None or delta>best[0]: best=(delta,i)
            if best is None: break
            st[best[1]][1]+=d; total+=d
        return tuple(idx[i][(s if m else None, m)] for i,(s,m) in enumerate(st))
    memo={}
    def fit(c):
        if c not in memo:
            v=0;mn=0;u=0;cnt={'G':0,'F':0,'C':0}
            for i,g in enumerate(c):
                _,va,m,us,s=opts[i][g]; v+=va; mn+=m;u+=us
                if s: cnt[s]+=1
            dist=abs(240-mn)+max(0,8-u)+max(0,u-10)+sum(abs(cnt[k]-SL[k]) for k in SL)
            memo[c]=(v-1000*dist,v,dist)
        return memo[c][0]
    R=rep if repair else (lambda c:tuple(c))
    P=[R([rng.randrange(len(o)) for o in opts]) for _ in range(pop)]
    for _ in range(gen-1):
        P.sort(key=fit,reverse=True); N=P[:2]
        while len(N)<pop:
            a=max((rng.choice(P) for _ in range(3)),key=fit); b=max((rng.choice(P) for _ in range(3)),key=fit)
            g=[rng.choice(x) for x in zip(a,b)]
            for i in range(len(g)):
                if rng.random()<mut: g[i]=rng.randrange(len(opts[i]))
            N.append(R(g))
        P=N
    best=max(P,key=fit)
    greedy=rep([0]*len(opts)); fit(greedy)
    return memo[best][1],memo[best][2]==0,memo[greedy][1],memo[greedy][2]==0
def work(opts):
    best=exact(opts)
    out={}
    for k,(a,b,m) in {'50x40 mut .05':(50,40,.05),'100x100 mut .10':(100,100,.10)}.items():
        t=time.time(); seeds=[run(opts,a,b,m,s) for s in (42,43,44)]
        out[k]=([(best-v)/best for v,f,_,_ in seeds if f],np.mean([f for _,f,_,_ in seeds]),(time.time()-t)/3)
    _,_,gv,gf=seeds[0]
    out['greedy repair only']=([(best-gv)/best] if gf else [],float(gf),0.0)
    return out
if __name__=='__main__':
    tg=games[['playerteamId','gameId','date']].sample(400,random_state=0).values.tolist()
    inst=[]
    for t,g,d in tg:
        i=instance(t,g,d)
        if i and len(i)>=9: inst.append(i)
        if len(inst)==40: break
    for rho in (0.0,0.04):
        with Pool(8) as pool: out=pool.map(work,[[options(x,rho) for x in i] for i in inst])
        print('rho',rho,'instances',len(out))
        for k in out[0]:
            g=[x for r in out for x in r[k][0]]
            print(f"  {k:20s} feasible {np.mean([r[k][1] for r in out]):.2f} mean gap {100*np.mean(g):.2f}% max {100*max(g):.2f}% optimal {np.mean(np.array(g)<1e-4):.2f} secs {np.mean([r[k][2] for r in out]):.2f}")
