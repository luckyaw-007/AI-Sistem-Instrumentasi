import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Circle, Rectangle, FancyArrowPatch
import numpy as np
OUT="out"
def box(ax,x,y,w,h,txt,fc,fs=8.5,bold=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.02,rounding_size=0.08",fc=fc,ec="#2d3748",lw=1))
    ax.text(x+w/2,y+h/2,txt,ha="center",va="center",fontsize=fs,fontweight="bold" if bold else "normal",wrap=True)
def arr(ax,x1,y1,x2,y2):
    ax.add_patch(FancyArrowPatch((x1,y1),(x2,y2),arrowstyle="-|>",mutation_scale=12,color="#2d3748",lw=1.2))
# ---- Arsitektur
fig,ax=plt.subplots(figsize=(11,5.2)); ax.set_xlim(0,11); ax.set_ylim(0,5.2); ax.axis("off")
box(ax,0.1,2.1,1.5,1.0,"Motor induksi\n+ bearing\nSKF 6205","#e2e8f0")
box(ax,1.95,2.1,1.5,1.0,"Akselerometer\n+ DAQ\nfs = 12 kHz","#e2e8f0")
box(ax,3.8,2.1,1.6,1.0,"Pra-pemrosesan\nsegmen 1 s,\nhapus DC","#bee3f8")
box(ax,5.75,3.35,1.9,1.1,"Fitur domain waktu\nRMS, Peak, CF, Kurtosis,\nSkewness, SF, IF","#bee3f8",fs=8)
box(ax,5.75,0.75,1.9,1.1,"Spektrum envelope\nBPF 2–5 kHz + Hilbert\n→ EnvBPFO/BPFI/BSF","#bee3f8",fs=8)
box(ax,7.95,0.75,0.45,3.7,"Vektor\nfitur\n10-D","#e9d8fd",fs=7.5,bold=True)
box(ax,8.6,3.5,1.25,0.95,"JST MLP\n10–12–4\n(jenis rusak)","#c6f6d5",fs=8)
box(ax,8.6,2.12,1.25,0.95,"FIS Mamdani\n27 aturan\n(pakar)","#fefcbf",fs=8)
box(ax,8.6,0.75,1.25,0.95,"ANFIS\nSugeno\n(data)","#fed7aa",fs=8)
box(ax,10.05,1.0,0.9,3.2,"Logika\nkeputusan\n+\nrekomen-\ndasi\n(GUI)","#fbd38d",fs=7.5,bold=True)
arr(ax,1.6,2.6,1.95,2.6); arr(ax,3.45,2.6,3.8,2.6)
arr(ax,5.4,2.8,5.75,3.8); arr(ax,5.4,2.4,5.75,1.3)
arr(ax,7.65,3.9,7.95,3.9); arr(ax,7.65,1.3,7.95,1.3)
arr(ax,8.4,3.97,8.6,3.97); arr(ax,8.4,2.6,8.6,2.6); arr(ax,8.4,1.22,8.6,1.22)
arr(ax,9.85,3.97,10.05,3.6); arr(ax,9.85,2.6,10.05,2.6); arr(ax,9.85,1.22,10.05,1.6)
ax.text(9.22,3.3,"10 fitur",fontsize=7,ha="center",style="italic")
ax.text(9.22,1.93,"DFI, RMS, K",fontsize=7,ha="center",style="italic")
ax.text(9.22,0.55,"log10(DFI,RMS,K)",fontsize=7,ha="center",style="italic")
ax.text(2.7,4.6,"(1) Akuisisi / model simulasi sinyal",fontsize=9,ha="center",fontweight="bold",color="#4a5568")
ax.text(5.7,4.85,"(2) Ekstraksi fitur",fontsize=9,ha="center",fontweight="bold",color="#4a5568")
ax.text(9.22,4.85,"(3) Inferensi cerdas",fontsize=9,ha="center",fontweight="bold",color="#4a5568")
ax.text(10.5,4.45,"(4) Keputusan",fontsize=9,ha="center",fontweight="bold",color="#4a5568")
fig.tight_layout(); fig.savefig(f"{OUT}/fig_arsitektur.png",dpi=170); plt.close(fig)

# ---- Geometri bearing
fig,ax=plt.subplots(1,2,figsize=(9,4.2),gridspec_kw=dict(width_ratios=[1,1.2]))
a=ax[0]; a.set_aspect("equal"); a.axis("off")
a.add_patch(Circle((0,0),2.3,fc="#cbd5e0",ec="k")); a.add_patch(Circle((0,0),1.95,fc="white",ec="k"))
a.add_patch(Circle((0,0),1.2,fc="#cbd5e0",ec="k")); a.add_patch(Circle((0,0),0.85,fc="#edf2f7",ec="k"))
for k in range(9):
    th=2*np.pi*k/9; a.add_patch(Circle((1.575*np.cos(th),1.575*np.sin(th)),0.36,fc="#4a5568",ec="k"))
a.add_patch(Circle((0,0),1.575,fill=False,ls="--",ec="#e53e3e"))
a.annotate("",xy=(1.575,0),xytext=(-1.575,0),arrowprops=dict(arrowstyle="<->",color="#e53e3e"))
a.text(0,0.15,"D (pitch)",ha="center",color="#e53e3e",fontsize=9)
a.text(0,2.5,"outer race",ha="center",fontsize=8); a.text(0,-0.6,"inner race",ha="center",fontsize=8)
a.text(1.9,1.5,"bola (d)",fontsize=8); a.set_xlim(-2.6,2.9); a.set_ylim(-2.6,2.8)
a.set_title("Penampang bearing SKF 6205 (n = 9)",fontsize=10)
a=ax[1]; a.axis("off")
rows=[["Parameter","Nilai"],["Jumlah bola n","9"],["Diameter bola d","7,94 mm"],["Diameter pitch D","39,04 mm"],["Sudut kontak φ","0°"],
["BPFO","3,5848·fr"],["BPFI","5,4152·fr"],["2×BSF","4,7135·fr"],["FTF","0,3983·fr"],["@1797 rpm (fr=29,95 Hz)","BPFO 107,4 | BPFI 162,2 | 2BSF 141,2 Hz"]]
t=a.table(cellText=rows,loc="center",cellLoc="left",colWidths=[0.45,0.55]); t.auto_set_font_size(False); t.set_fontsize(8.5); t.scale(1,1.45)
for j in range(2): t[0,j].set_facecolor("#bee3f8"); t[0,j].set_text_props(fontweight="bold")
a.set_title("Geometri & frekuensi karakteristik",fontsize=10)
fig.tight_layout(); fig.savefig(f"{OUT}/fig_bearing_geometri.png",dpi=170); plt.close(fig)

# ---- Tata letak GUI
fig,ax=plt.subplots(figsize=(10,5.6)); ax.set_xlim(0,10); ax.set_ylim(0,5.6); ax.axis("off")
ax.add_patch(Rectangle((0,0),10,5.6,fc="#f7fafc",ec="#2d3748",lw=1.5)); ax.add_patch(Rectangle((0,5.25),10,0.35,fc="#2b6cb0"))
ax.text(0.15,5.42,"Simulator Diagnosis Bearing Motor - JST + Logika Fuzzy",color="white",fontsize=9,va="center",fontweight="bold")
ax.add_patch(Rectangle((0.1,0.1),2.5,5.05,fc="white",ec="#a0aec0")); ax.text(0.2,4.95,"Pengaturan",fontsize=8.5,fontweight="bold")
items=["Sumber sinyal  [Simulasi ▾]","Kondisi bearing  [Inner Race ▾]","Severity (0-1)  [0.65 ⇕]","Kecepatan (rpm)  [1772]","Noise (g rms)  [0.06 ⇕]","fs file (Hz)  [12000]","File: -"]
for i,s in enumerate(items): ax.text(0.2,4.65-0.27*i,s,fontsize=7.2)
ax.add_patch(Rectangle((0.2,2.55),2.3,0.22,fc="#e2e8f0",ec="#a0aec0")); ax.text(1.35,2.66,"Muat File Sinyal...",fontsize=7,ha="center",va="center")
ax.add_patch(Rectangle((0.2,2.22),2.3,0.25,fc="#2b6cb0")); ax.text(1.35,2.345,"SIMULASIKAN & DIAGNOSIS",fontsize=7,ha="center",va="center",color="white",fontweight="bold")
ax.add_patch(Rectangle((0.2,0.5),2.3,1.6,fc="#edf2f7",ec="#a0aec0")); ax.text(0.25,2.0,"Hasil diagnosis (fitur, kelas,\nkeparahan, status, tindakan)",fontsize=6.8,va="top",family="monospace")
ax.add_patch(Rectangle((0.2,0.17),2.3,0.25,fc="#e2e8f0",ec="#a0aec0")); ax.text(1.35,0.295,"Ekspor Laporan (.txt)",fontsize=7,ha="center",va="center")
def panel(x,y,w,h,title,draw):
    ax.add_patch(Rectangle((x,y),w,h,fc="white",ec="#a0aec0")); ax.text(x+0.08,y+h-0.18,title,fontsize=7.5,fontweight="bold"); draw(x,y,w,h)
rng=np.random.default_rng(3)
def d1(x,y,w,h):
    t=np.linspace(0,1,400); s=0.1*rng.standard_normal(400); s[::40]+=0.9
    ax.plot(x+0.15+t*(w-0.3),y+h/2-0.1+s*0.35,lw=.5,color="#2f855a")
def d2(x,y,w,h):
    f=np.linspace(0,1,300); e=0.03*rng.random(300)
    for p in (0.32,0.64,0.96): e+=0.6*np.exp(-((f-p)/0.006)**2)
    ax.plot(x+0.15+f*(w-0.3),y+0.25+e*(h-0.8),lw=.6,color="k")
    for p,c in ((0.215,"#dd6b20"),(0.32,"#2f855a"),(0.28,"#9b2c2c")): ax.plot([x+0.15+p*(w-0.3)]*2,[y+0.25,y+h-0.4],ls="--",color=c,lw=.8)
def d3(x,y,w,h):
    v=[.02,.01,.95,.02]; cs=["#2b6cb0","#dd6b20","#2f855a","#9b2c2c"]
    for i in range(4): ax.add_patch(Rectangle((x+0.4+i*(w-0.6)/4,y+0.3),(w-0.6)/5,v[i]*(h-0.8),fc=cs[i]))
def d4(x,y,w,h):
    cx,cy,r=x+w/2,y+0.75,0.9; cs=["#38a169","#d69e2e","#dd6b20","#e53e3e","#742a2a"]
    for i in range(5):
        th=np.linspace(np.pi-i*np.pi/5,np.pi-(i+1)*np.pi/5,30)
        ax.plot(cx+r*np.cos(th),cy+r*np.sin(th),lw=7,color=cs[i],solid_capstyle="butt")
    th=np.pi*(1-0.74); ax.plot([cx,cx+0.75*np.cos(th)],[cy,cy+0.75*np.sin(th)],color="k",lw=2)
    ax.text(cx,y+0.3,"73,8 / 100 → BERAT",ha="center",fontsize=7.5,fontweight="bold"); ax.text(cx,y+0.1,"Mamdani: 78,7 | ANFIS: 68,9",ha="center",fontsize=6.5)
panel(2.75,2.7,3.55,2.45,"Sinyal vibrasi (200 ms)",d1); panel(6.4,2.7,3.5,2.45,"Spektrum envelope + BPFO/BPFI/2xBSF",d2)
panel(2.75,0.1,3.55,2.5,"JST: probabilitas jenis kerusakan",d3); panel(6.4,0.1,3.5,2.5,"Fuzzy: gauge indeks keparahan",d4)
fig.tight_layout(); fig.savefig(f"{OUT}/fig_gui_layout.png",dpi=170); plt.close(fig)
