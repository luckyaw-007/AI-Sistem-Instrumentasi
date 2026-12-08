import numpy as np, scipy.io as sio, re, json, sys
sys.argv=['x','/tmp/ignore']
d=sio.loadmat('../02_Program_MATLAB/hasil/dataset_fitur.mat')
X=d['X']; y=d['y'].ravel().astype(int); sev=d['sev'].ravel()
itr=d['itr'].ravel()-1; iva=d['iva'].ravel()-1; ite=d['ite'].ravel()-1
tgt=100*sev
# --- Mamdani (parameter identik)
def trimf(x,a,b,c):
    x=np.asarray(x,float); y1=np.where(b>a,(x-a)/(b-a+1e-12),(x>=a)*1.); y2=np.where(c>b,(c-x)/(c-b+1e-12),(x<=c)*1.)
    return np.clip(np.minimum(y1,y2),0,1)
def trapmf(x,a,b,c,d_):
    x=np.asarray(x,float); y1=np.ones_like(x) if b==a else (x-a)/(b-a); y2=np.ones_like(x) if d_==c else (d_-x)/(d_-c)
    return np.clip(np.minimum(np.minimum(y1,1),y2),0,1)
MF={"DFI":([0,150],[0,0,6,15],[8,35,70],[45,90,150,150]),"RMS":([0,.4],[0,0,.09,.11],[.09,.13,.18],[.14,.2,.4,.4]),"K":([0,30],[0,0,3.3,4.5],[3.5,7,11],[9,14,30,30])}
OUT=[[0,0,20],[5,25,45],[30,50,70],[55,75,95],[80,100,100]]
R=[[[0,0,1],[0,1,1],[1,2,2]],[[1,1,2],[1,2,2],[2,3,3]],[[2,2,3],[2,2,3],[3,4,4]]]
Z=np.linspace(0,100,101); MU=np.array([trimf(Z,*o) for o in OUT])
def mfin(n,v):
    r,L,M,H=MF[n]; v=np.clip(v,*r); return [trapmf(v,*L),trimf(v,*M),trapmf(v,*H)]
def mam(a,b,c):
    A,B,C=mfin("DFI",a),mfin("RMS",b),mfin("K",c); agg=np.zeros(101)
    for i in range(3):
        for j in range(3):
            for k in range(3):
                w=min(A[i],B[j],C[k])
                if w>0: agg=np.maximum(agg,np.minimum(w,MU[R[i][j][k]]))
    return (agg*Z).sum()/agg.sum()
dfi=X[:,7:10].max(1)
SI=np.array([mam(a,b,c) for a,b,c in zip(dfi,X[:,0],X[:,3])])
# --- ANFIS dari file .fis
txt=open('../02_Program_MATLAB/hasil/BearingSeverity_ANFIS.fis').read()
inmf=[[list(map(float,m.split())) for m in re.findall(r"\[Input%d\].*?(?=\[)"%i,txt,re.S)[0] and re.findall(r"gbellmf',\[([^\]]*)\]",re.findall(r"\[Input%d\](.*?)\n\n"%i,txt,re.S)[0])] for i in (1,2,3)]
outmf=[list(map(float,m.split())) for m in re.findall(r"linear',\[([^\]]*)\]",txt)]
rules=[list(map(int,l.split(',')[0].split())) for l in re.findall(r"^(\d+ \d+ \d+, \d+)",txt,re.M)]
rng_in=[list(map(float,r.split())) for r in re.findall(r"Range=\[([^\]]*)\]",txt)][:3]
def gbell(x,a,b,c): return 1/(1+np.abs((x-c)/a)**(2*b))
def anfis(Zi,clip=False):
    if clip: Zi=np.column_stack([np.clip(Zi[:,i],*rng_in[i]) for i in range(3)])
    W=np.array([np.prod([gbell(Zi[:,k],*inmf[k][r[k]-1]) for k in range(3)],axis=0) for r in rules]).T
    F=np.array([Zi@np.array(o[:3])+o[3] for o in outmf]).T
    return (W*F).sum(1)/W.sum(1)
Zi=np.log10(np.column_stack([dfi,X[:,0],X[:,3]]))
for clip in (False,True):
    SA=np.clip(anfis(Zi,clip),0,100)
    print('clip',clip,'ANFIS RMSE uji',np.sqrt(np.mean((SA[ite]-tgt[ite])**2)).round(3))
SA=np.clip(anfis(Zi,False),0,100)
cat=lambda v: np.digitize(v,[20,40,60,80])
ct=cat(tgt); SF=(SI+SA)/2
res={}
for nm,S in (("mamdani",SI),("anfis",SA),("fusi",SF)):
    res[nm]=dict(rmse=float(np.sqrt(np.mean((S[ite]-tgt[ite])**2))), r=float(np.corrcoef(S[ite],tgt[ite])[0,1]),
        acc=float(np.mean(cat(S)[ite]==ct[ite])), pm1=float(np.mean(np.abs(cat(S)[ite]-ct[ite])<=1)))
    print(nm,{k:round(v,4) for k,v in res[nm].items()})
cm=np.zeros((5,5),int)
for i in ite: cm[ct[i],cat(SF)[i]]+=1
print(cm); res['cm_cat_fusi']=cm.tolist()
cls=["Normal","Outer Race","Inner Race","Ball"]
means={cls[c]:X[y==c].mean(0).round(3).tolist() for c in range(4)}
for k,v in means.items(): print(k,v)
res['means']=means
# sampel uji rusak berkeparahan rendah
for c in (2,3):
    m=[i for i in ite if y[i]==c]; print(cls[c],'n uji',len(m),'s<0.1:',sum(sev[i]<0.1 for i in m), sorted(sev[m])[:4])
print('test class counts',[int(sum(y[ite]==c)) for c in range(4)])
json.dump(res,open('metrik_verifikasi.json','w'),indent=1)
