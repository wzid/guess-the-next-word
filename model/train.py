import torch,numpy as np,json,time,math,sys,torch.nn as nn,torch.nn.functional as F
torch.manual_seed(0); torch.set_num_threads(2)
D,H,NL,T=192,4,4,64
class Block(nn.Module):
    def __init__(s): super().__init__(); s.a=nn.LayerNorm(D); s.q=nn.Linear(D,3*D,bias=False); s.o=nn.Linear(D,D,bias=False); s.b=nn.LayerNorm(D); s.f=nn.Sequential(nn.Linear(D,4*D),nn.GELU(),nn.Linear(4*D,D))
    def forward(s,x):
        B,L,_=x.shape; q,k,v=s.q(s.a(x)).view(B,L,3,H,D//H).permute(2,0,3,1,4)
        x=x+s.o(F.scaled_dot_product_attention(q,k,v,is_causal=True).transpose(1,2).reshape(B,L,D)); return x+s.f(s.b(x))
class LM(nn.Module):
    def __init__(s,V): super().__init__(); s.e=nn.Embedding(V,D); s.p=nn.Embedding(T,D); s.h=nn.Sequential(*[Block() for _ in range(NL)]); s.n=nn.LayerNorm(D); s.bias=nn.Parameter(torch.zeros(V)); [nn.init.normal_(m.weight,0,.02) for m in s.modules() if isinstance(m,(nn.Linear,nn.Embedding))]
    def forward(s,i): return s.n(s.h(s.e(i)+s.p(torch.arange(i.shape[1]))))
    def logits(s,x): return x@s.e.weight.T+s.bias
if __name__=='__main__':
    V=json.load(open('vocab.json')); isw=torch.tensor([w[0].isalpha() for w in V]); X=torch.from_numpy(np.load('train.npy').astype(np.int64)); val=X[-256:]; X=X[:-256]
    m=LM(len(V)); print('params',sum(p.numel() for p in m.parameters()),'chunks',len(X)); opt=torch.optim.AdamW(m.parameters(),3e-3,betas=(.9,.98),weight_decay=.05)
    B=24; steps=int(sys.argv[1]) if len(sys.argv)>1 else len(X)//B; t0=time.time(); seen=0
    marks=[0,1e4,3e4,1e5,3e5,1e6,3e6,1e18]; k=0; log=[]
    def ck(name):
        m.eval()
        with torch.no_grad(): l=sum(F.cross_entropy(m.logits(m(v[:,:-1])).flatten(0,1),v[:,1:].flatten()).item() for v in val.split(32))/8
        m.train(); torch.save(m.state_dict(),f'ck_{name}.pt'); log.append((int(seen),l,time.time()-t0)); json.dump(log,open('log.json','w')); print('CK',name,int(seen),round(l,3),round(time.time()-t0),flush=True)
    for s in range(steps):
        while seen>=marks[k]: ck(k); k+=1
        lr=3e-3*min(1,(s+1)/150)*(.05+.95*.5*(1+math.cos(math.pi*s/steps)))
        for g in opt.param_groups: g['lr']=lr
        b=X[s*B:s*B+B]; loss=F.cross_entropy(m.logits(m(b[:,:-1])).flatten(0,1),b[:,1:].flatten()); opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(m.parameters(),1.); opt.step(); seen+=isw[b[:,1:]].sum().item()
        if s%200==0: print(s,round(loss.item(),3),int(seen),round(time.time()-t0),flush=True)
    ck(k)
