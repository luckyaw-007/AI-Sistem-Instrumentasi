import os, glob, numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
import sys
M=sys.argv[1] if len(sys.argv)>1 else "M250"
R=f"output_{M}LV/raw_CSI_export"
def load(path):
    hdr={}; 
    with open(path) as fh:
        lines=fh.readlines()
    for i,l in enumerate(lines):
        if l.startswith("-----"): start=i+1; break
        if ":" in l: k,v=l.split(":",1); hdr[k.strip()]=v.strip()
    d=pd.read_csv(path,skiprows=start); return hdr,d
panels=[("0_NORMAL","MIH_spectrum",400,"Normal - MIH"),
        ("1_UNBALANCE","MIH_spectrum",400,"Unbalance - MIH (1X radial)"),
        ("2_MISALIGNMENT","MIA_spectrum",400,"Misalignment - MIA (1X+2X aksial)"),
        ("3_LOOSENESS","MOV_spectrum",400,"Looseness - MOV (harmonik + 0.5X)"),
        ("4_BEARING_OUTER_RACE","MIP_peakvue_spectrum",500,"Bearing outer race - PeakVue MIP (BPFO)"),
        ("5_BEARING_INNER_RACE","MIP_peakvue_spectrum",500,"Bearing inner race - PeakVue MIP (BPFI +/-1X)"),
        ("6_GEAR_WEAR","CIH_spectrum",2000,"Gear wear - CIH (GMF + sideband)"),
        ("7_AIREND_ROTOR_LOBE","COH_spectrum",1000,"Airend rotor - COH (lobe pass)"),
        ("8_ELECTRICAL_2FL","MIH_spectrum",400,"Electrical - MIH (2xFL 100 Hz)")]
fig,axs=plt.subplots(3,3,figsize=(15,10),constrained_layout=True)
for ax,(c,f,xmax,title) in zip(axs.flat,panels):
    h,d=load(f"{R}/{c}/{f}.csv")
    x,y=d.iloc[:,0],d.iloc[:,1]; m=x<=xmax
    ax.plot(x[m],y[m],color="#257de0",lw=0.9)
    ax.set_title(title,fontsize=10,color="#191919",loc="left")
    ax.set_xlim(0,xmax); ax.set_ylim(bottom=0)
    ax.set_xlabel("Frekuensi (Hz)",fontsize=8,color="#666666")
    ax.set_ylabel(d.columns[1].replace("Amplitude_","").replace("mm_s","mm/s").replace("_"," "),fontsize=8,color="#666666")
    ax.tick_params(labelsize=7,colors="#666666")
    for s in ("top","right"): ax.spines[s].set_visible(False)
    ax.grid(alpha=0.25,lw=0.5)
    rpm=float(h["Speed (RPM)"]); ax.text(0.98,0.95,f"{rpm:.0f} rpm",transform=ax.transAxes,ha="right",va="top",fontsize=8,color="#666666")
fig.suptitle(f"DATA SIMULASI - spektrum gaya CSI 2140, kompresor IR {M}-LV (1 sampel per kelas)",fontsize=12,color="#191919")
fig.savefig(f"output_{M}LV/preview_spektrum_per_kelas_{M}LV.png",dpi=130)
