import re,glob,os,json,collections,random
HOLD={'308','834','8164','55','113','35','863'}; DROP={'10554'}
def load(d):
    n=d.rsplit('_',1)[1]
    for s in ('-0','-8',''):
        f=f'{d}/{n}{s}.txt'
        if os.path.exists(f):
            b=open(f,'rb').read(); t=b.decode('utf-8') if s=='-0' else b.decode('latin-1')
            break
    m=re.search(r'\*\*\* ?START OF TH[^\n]*\n',t); a=m.end() if m else 0
    m=re.search(r'\*\*\* ?END OF TH|End of (the )?Project Gutenberg',t); z=m.start() if m else len(t)
    t=t[a:z].replace('\r','').lstrip('\ufeff')
    t=t.replace('\u2019',"'").replace('\u2018',"'").replace('\u201c','"').replace('\u201d','"').replace('\u2014','--').replace('_','')
    paras=[re.sub(r'\s+',' ',p).strip() for p in re.split(r'\n\s*\n',t)]
    return n,[p for p in paras if len(p)>1 and 'Gutenberg' not in p and not re.fullmatch(r'[^a-z]*',p)]
TOK=re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)*|\d+|--|[.,;:!?\"()]|'")
if __name__=='__main__':
    tr=[];ho={}
    for d in sorted(glob.glob('gb/*_*')):
        n,p=load(d)
        if n in DROP: continue
        w=sum(len(x.split()) for x in p); print(d,len(p),w,'HOLD' if n in HOLD else '')
        if n in HOLD: ho[d.split('/')[1]]=p
        else: tr.append(p)
    c=collections.Counter()
    toks=[]
    for b in tr:
        seq=[]
        for p in b: seq+=[t.lower() if not t.isdigit() else '<num>' for t in TOK.findall(p)]+['<p>']
        toks.append(seq); c.update(seq)
    V=['<unk>']+[w for w,_ in c.most_common(12287)]; ix={w:i for i,w in enumerate(V)}
    import numpy as np
    arrs=[np.array([ix.get(t,0) for t in s],dtype=np.uint16) for s in toks]
    tot=sum(map(len,arrs)); words=sum(v for k,v in c.items() if k[0].isalpha()); print('tokens',tot,'words',words,'unk',sum((a==0).sum() for a in arrs)/tot)
    L=65; ch=[a[i:i+L] for a in arrs for i in range(0,len(a)-L,L-1)]; random.seed(1); random.shuffle(ch)
    np.save('train.npy',np.stack(ch)); json.dump(V,open('vocab.json','w')); json.dump(ho,open('hold.json','w'))
