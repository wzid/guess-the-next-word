# Pick passages from books the model never saw, choose betting points, and record every checkpoint's odds.
import json,random,re,torch,numpy as np,sys
from prep import TOK
from train import LM,T
random.seed(11); torch.manual_seed(11); torch.set_num_threads(2)
V=json.load(open('vocab.json')); ix={w:i for i,w in enumerate(V)}; ho=json.load(open('hold.json'))
CK=[int(x[0]) for x in json.load(open('log.json'))]; models=[]
for k in range(len(CK)): m=LM(len(V)); m.load_state_dict(torch.load(f'ck_{k}.pt')); m.eval(); models.append(m)
META={'308':('Three Men in a Boat','Jerome K. Jerome',1889),'834':('The Memoirs of Sherlock Holmes','Arthur Conan Doyle',1893),'8164':('My Man Jeeves','P. G. Wodehouse',1919),'55':('The Wonderful Wizard of Oz','L. Frank Baum',1900),'113':('The Secret Garden','Frances Hodgson Burnett',1911),'35':('The Time Machine','H. G. Wells',1895),'863':('The Mysterious Affair at Styles','Agatha Christie',1920)}
BAD=re.compile(r"\b(blacks?|natives?|savages?|negro\w*|nigg\w*|dark(y|ies)|heathens?|jews?|gips\w+|gyps\w+|indians?|coolies?|chin(ese|ee)|suicid\w*|hang(ed)? (him|her|my)self|poison\w*|strychnine|murder\w*|corpse|blood\w*|kill\w*|dead|rape\w*|hysteri\w*|hunchback|cripple\w*|gay|queer|ejaculat\w*|intercourse|damn\w*|overdose|convuls\w*|shoot (himself|myself|herself)|obscure that|after the story|guardian of the gate|slave\w*|chapter|illustration|project|etext|opium|morphi\w*|cocaine|whip\w*|fat)\b",re.I)
isw=torch.tensor([bool(re.fullmatch(r"[a-z]+(?:'[a-z]+)*",w)) for w in V]); isw[0]=False
# never offer as a distractor: names (mostly capitalised in the text) or blocked words
caps=__import__('collections').Counter(); low=caps.copy()
for ps in ho.values():
    for p in ps:
        for m in re.finditer(r"(?<=[a-z,] )([A-Za-z']+)",p): (caps if m[1][0].isupper() and m[1]!='I' and not m[1].startswith("I'") else low)[m[1].lower()]+=1
import glob
from prep import load,HOLD
for d in glob.glob('gb/*_*'):
    n,ps=load(d)
    for p in ps:
        for m in re.finditer(r"(?<=[a-z,] )([A-Za-z']+)",p): (caps if m[1][0].isupper() and m[1]!='I' and not m[1].startswith("I'") else low)[m[1].lower()]+=1
name={w for w in caps if caps[w]>low[w]}
df=__import__('collections').Counter(w for a in [load(d)[1] for d in glob.glob('gb/*_*')] for w in {t.lower() for p in a for t in TOK.findall(p)})
ok=torch.tensor([bool(isw[i]) and df[w]>=8 and '\'' not in w and w not in name and not BAD.search(w) and (len(w)>1 or w in('a','i')) for i,w in enumerate(V)])
@torch.no_grad()
def dist(m,ids): return torch.softmax(m.logits(m(torch.tensor([ids[-T:]]))[0,-1]),-1)
common=torch.zeros(len(V),dtype=torch.bool); common[1:75]=True; PER=int(sys.argv[1]) if len(sys.argv)>1 else 20; MIX=[tuple(map(int,x.split(','))) for x in sys.argv[2:]];
cnt=np.bincount(np.load('train.npy').ravel(),minlength=len(V)); uni=torch.tensor(cnt,dtype=torch.float)**.6*ok
out=[]; seen_txt=set()
for d,ps in ho.items():
    title,author,year=META[d.rsplit('_',1)[1]]; made=0; tries=0
    while made<PER and tries<9000:
        tries+=1; i=random.randrange(8,len(ps)-8); sel=[]; n=0
        while n<100 and i<len(ps)-4: sel.append(ps[i]); n+=len(ps[i].split()); i+=1
        if not 100<=n<=190 or len(sel)>6 or BAD.search(' '.join(sel)) or any(p.isupper() or len(p.split())<4 for p in sel[:1]) or any(q in seen_txt for q in sel): continue
        if not re.match(r'["A-Z]',sel[0]) or any(re.search(r'\*|\[|\d{3}|^\s*[IVX]+\.',p) for p in sel) or sel[-1][-1] not in '."?!' or any('`' in p or p[-1]==':' and p is sel[-1] or len(p.split())<3 and p[-1] not in '.!?"' for p in sel): continue
        ids=[ix['<p>']]; pos=[]                               # ids of everything before each word; pos=(token index, paragraph, char start, end)
        for pi,p in enumerate(sel):
            for m in TOK.finditer(p): pos.append((len(ids),pi,m.start(),m.end(),m[0])); ids.append(ix.get('<num>' if m[0].isdigit() else m[0].lower(),0))
            ids.append(ix['<p>'])
        if ids.count(0)/len(ids)>.03: continue
        # candidate betting points: ordinary words, spaced out, uncertain but not hopeless for the final model
        bets=[]; k=0; last=24
        order=[q for q in pos if q[0]>24]
        while len(bets)<7:
            nxt=[q for q in order if last+6<=q[0]<=last+20]
            if not nxt: break
            random.shuffle(nxt); hit=None
            for q in nxt:
                w=q[4].lower(); t=ix.get(w,0)
                if not t or not ok[t] or (common[t] and random.random()<.7) or (q[4][0].isupper() and w!='i'): continue
                pr=dist(models[-1],ids[:q[0]]); P=pr*ok; P[t]=0; r=P.sum(); p_true=pr[t].item()
                if p_true<.0005: continue
                same=(common==common[t]) if random.random()<.75 else torch.ones(len(V),dtype=torch.bool)
                cand=[]
                for src,n,top in MIX:                            # wrong answers: samples from a checkpoint's own favourites
                    d=dist(models[src],ids[:q[0]])*ok*same; d[cand+[t]]=0; v,ix_=d.topk(top); cand+=ix_[torch.multinomial(v,n)].tolist()
                u=uni*same; u[cand+[t]]=0; k4=4-len(cand); cand+=torch.multinomial(u,k4).tolist() if k4 else []   # the rest: random ordinary words
                five=cand+[t]; z=pr[five]/pr[five].sum()
                if z.max()>.97 and random.random()<.8: continue
                hit=(q,five); break
            if not hit: last+=6; continue
            q,five=hit; random.shuffle(five); t=ix[q[4].lower()]
            odds=[]
            for m in models: pr=dist(m,ids[:q[0]])[five]; odds.append([round(x,4) for x in (pr/pr.sum()).tolist()])
            bets.append({'p':q[1],'a':q[2],'b':q[3],'w':[V[x] for x in five],'t':five.index(t),'o':odds}); last=q[0]
        if len(bets)<7: continue
        end=bets[-1]; paras=[p for j,p in enumerate(sel) if j<=end['p']]
        if len(paras)==end['p']+1 and end['b']<len(paras[-1])-140:   # stop at the end of the sentence after the last bet
            m=re.search(r'(?<!Mr)(?<!Mrs)(?<!Dr)(?<!St)(?<!No)[.!?]["\']?(?= |$)',paras[-1][end['b']:]); paras[-1]=paras[-1][:end['b']+(m.end() if m else 10**6)]
        seen_txt.update(sel); out.append({'title':title,'author':author,'year':year,'text':paras,'bets':bets}); made+=1
    print(title,made,tries,flush=True)
random.shuffle(out); json.dump({'read':CK,'rounds':out},open('rounds.json','w'),ensure_ascii=False,separators=(',',':'))
L=np.array([[-np.log2(max(1e-4,b['o'][k][b['t']])) for k in range(len(CK))] for r in out for b in r['bets']])
print('bits per bet by checkpoint',dict(zip(CK,L.mean(0).round(3)))); print('model with the 1% floor',(-np.log2(.95*2.0**-L[:,-1]+.01)).mean().round(3),'top-1 accuracy',np.mean([int(np.argmax(b['o'][-1]))==b['t'] for r in out for b in r['bets']]).round(3))
fl=lambda o,t:.95*o[t]/sum(o)+.01
curve=[float(np.mean([-np.log2(fl(b['o'][k],b['t'])) for r in out for b in r['bets']])) for k in range(len(CK))]
print('floored curve',[round(c,3) for c in curve]); keep=range(3 if curve[3]>curve[4]+.01 else 4,len(CK))
for r in out:
    for b in r['bets']: b['o']=[b['o'][k] for k in keep]
nb=sum(1 for d in glob.glob('gb/*_*') if d.rsplit('_',1)[1] not in HOLD|{'10554'}); print('books',nb)
about=f"It is a small transformer with 4.2 million numbers inside, trained from nothing for this game on two processor cores. It read {nb} public-domain novels once, 6.3 million words, in 27 minutes. Big models work the same way, with vastly more text and far more numbers."
import os
with open('page/rounds.json','w') as f:
    f.write('['+json.dumps({'read':[round(CK[k],-3) for k in keep],'curve':[round(curve[k],3) for k in keep],'about':about}))
    for r in out: f.write(',\n'+json.dumps(r,ensure_ascii=False,separators=(',',':')))
    f.write(']\n')
print(os.path.getsize('page/rounds.json'),len(out))
