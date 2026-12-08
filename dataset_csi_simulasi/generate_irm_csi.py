#!/usr/bin/env python3
"""
Generator data getaran SIMULASI bergaya Emerson CSI 2140 / AMS Machinery Manager
untuk kompresor screw Ingersoll-Rand M200-LV / M250-LV (50 Hz, motor 4 kutub).
Pemakaian: python3 generate_irm_csi.py M250   (atau M200)

SEMUA DATA ADALAH SIMULASI (sintetis), bukan hasil pengukuran nyata.
Parameter kinematika di bagian KONFIGURASI adalah asumsi; ganti dengan data
nameplate / drawing aktual (rasio gear, jumlah lobe, tipe bearing) bila tersedia.

Keluaran (di folder OUT_DIR):
  <MODEL>LV_CSI_features.csv       : 1 baris per spektrum (sampel x titik ukur), fitur siap AI
  <MODEL>LV_CSI_spectra_1600L.mat  : semua spektrum kecepatan, Fmax 2000 Hz / 1600 lines (MATLAB)
  raw_CSI_export/<kelas>/...     : contoh ekspor teks gaya CSI (spektrum 6400 lines,
                                   waveform, PeakVue) untuk 1 sampel per kelas
"""
import os, math
import numpy as np
import pandas as pd
from scipy import signal, io as sio
from scipy.stats import kurtosis

# ---------------------------------------------------------------- KONFIGURASI
import sys
MODEL = (sys.argv[1] if len(sys.argv) > 1 else "M250").upper()
MODELS = {
    # kW, rentang rpm berbeban, gear bull/pinion (ASUMSI), bearing motor DE/NDE (ASUMSI: n, d_bola, D_pitch)
    "M200": dict(kw=200, rpm=(1479.0, 1487.0), z_bull=67, z_pinion=29,
                 de=("6319", 8, 34.925, 147.5), nde=("6316", 8, 28.575, 125.0), seed=2026),
    "M250": dict(kw=250, rpm=(1482.0, 1487.0), z_bull=73, z_pinion=29,
                 de=("6322", 8, 41.275, 175.0), nde=("6319", 8, 34.925, 147.5), seed=2027),
}
CFG = MODELS[MODEL]
SEED = CFG["seed"]
N_PER_CLASS = 40                  # jumlah pengukuran rute per kelas kondisi
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"output_{MODEL}LV")

F_LINE = 50.0                     # Hz, jaringan PLN
POLES = 4
RPM_RANGE = CFG["rpm"]            # motor 4P berbeban
Z_BULL, Z_PINION = CFG["z_bull"], CFG["z_pinion"]   # ASUMSI gear step-up motor -> rotor male
LOBES_MALE, LOBES_FEMALE = 4, 6   # ASUMSI profil rotor 4/6

def brg_factors(n, d, D, alpha_deg=0.0):
    r = d / D * math.cos(math.radians(alpha_deg))
    return dict(BPFO=n / 2 * (1 - r), BPFI=n / 2 * (1 + r),
                BSF=D / (2 * d) * (1 - r ** 2), FTF=0.5 * (1 - r))

# Bearing motor (ASUMSI, geometri pendekatan) - lihat MODELS di atas
BRG_DE = brg_factors(*CFG["de"][1:])
BRG_NDE = brg_factors(*CFG["nde"][1:])

# Akuisisi gaya CSI 2140
FMAX_V, LINES_V, AVG_V = 2000.0, 6400, 4          # spektrum kecepatan
FS_V = 2.56 * FMAX_V
N_V = int(2.56 * LINES_V)                          # 16384 sampel per blok
FS_HF = 25600.0                                    # akselerasi frekuensi tinggi
PV_HP, PV_DEC, PV_LINES = 1000.0, 10, 1600         # PeakVue: HP 1 kHz, Fmax 1 kHz
N_HF = int(2.56 * PV_LINES) * PV_DEC               # 40960 sampel (1.6 s)
RES_HZ = 3200.0                                    # resonansi struktur bearing (asumsi)

POINTS = [  # id, lokasi, arah, deskripsi
    ("MOH", "MO", "H", "Motor Outboard (NDE) Horizontal"),
    ("MOV", "MO", "V", "Motor Outboard (NDE) Vertical"),
    ("MOA", "MO", "A", "Motor Outboard (NDE) Axial"),
    ("MIH", "MI", "H", "Motor Inboard (DE) Horizontal"),
    ("MIV", "MI", "V", "Motor Inboard (DE) Vertical"),
    ("MIA", "MI", "A", "Motor Inboard (DE) Axial"),
    ("CIH", "CI", "H", "Compressor Inboard (gear/input) Horizontal"),
    ("CIV", "CI", "V", "Compressor Inboard (gear/input) Vertical"),
    ("CIA", "CI", "A", "Compressor Inboard (gear/input) Axial"),
    ("COH", "CO", "H", "Compressor Outboard (discharge end) Horizontal"),
    ("COV", "CO", "V", "Compressor Outboard (discharge end) Vertical"),
]
PV_POINTS = {"MO": "MOP", "MI": "MIP", "CI": "CIP"}  # titik PeakVue (radial)

CLASSES = ["NORMAL", "UNBALANCE", "MISALIGNMENT", "LOOSENESS",
           "BEARING_OUTER_RACE", "BEARING_INNER_RACE", "GEAR_WEAR",
           "AIREND_ROTOR_LOBE", "ELECTRICAL_2FL"]

ISO_LIMITS = (1.4, 2.8, 4.5)  # ISO 10816-3 grup 2 (15-300 kW; M200 & M250 masuk grup ini), pondasi rigid, mm/s RMS

rng = np.random.default_rng(SEED)
U = lambda a, b: rng.uniform(a, b)


# ---------------------------------------------------------------- kinematika
def kinematics(rpm):
    f1 = rpm / 60.0
    fm = f1 * Z_BULL / Z_PINION
    ff = fm * LOBES_MALE / LOBES_FEMALE
    return dict(f1=f1, fm=fm, ff=ff, LPF=LOBES_MALE * fm, GMF=Z_BULL * f1,
                FL2=2 * F_LINE, BPFO=BRG_DE["BPFO"] * f1, BPFI=BRG_DE["BPFI"] * f1,
                BPFO_NDE=BRG_NDE["BPFO"] * f1)


# ---------------------------------------------------------------- model komponen
def build_components(cls, s, k, phase_ref):
    """
    Mengembalikan dict per titik: list (freq_Hz, amp_mm/s_RMS, phase_deg)
    dan dict HF per lokasi (gmf_g, impact config, noise_g).
    s = severity 0..1 (0 untuk NORMAL).
    """
    f1, fm, ff, LPF, GMF = k["f1"], k["fm"], k["ff"], k["LPF"], k["GMF"]
    comps = {p[0]: [] for p in POINTS}
    ph1 = {}  # fase 1X per titik

    def add(pid, f, a, ph=None):
        if f < FMAX_V * 0.995 and a > 0:
            comps[pid].append((f, a, rng.uniform(0, 360) if ph is None else ph))

    dir_gain = {"H": 1.0, "V": 0.75, "A": 0.5}
    # --- baseline mesin sehat (semua kelas) ---
    th = phase_ref
    for pid, loc, d, _ in POINTS:
        g = dir_gain[d] * U(0.75, 1.25)
        mot = loc in ("MO", "MI")
        # fase 1X baseline: stabil, beda H-V ~90 deg
        p1 = (th + {"H": 0, "V": -90, "A": 40}[d] + (15 if loc == "MI" else 0)
              + (60 if loc in ("CI", "CO") else 0) + U(-10, 10)) % 360
        ph1[pid] = p1
        add(pid, f1, (0.75 if mot else 0.45) * g, p1)
        add(pid, 2 * f1, 0.25 * g * U(0.7, 1.3))
        add(pid, 3 * f1, 0.10 * g * U(0.6, 1.4))
        add(pid, k["FL2"], (0.12 if mot else 0.05) * g)
        add(pid, fm, (0.08 if mot else 0.38) * g)
        add(pid, ff, (0.04 if mot else 0.18) * g)
        lp = {"MO": 0.10, "MI": 0.18, "CI": 0.70, "CO": 0.90}[loc]
        add(pid, LPF, lp * g); add(pid, 2 * LPF, 0.35 * lp * g); add(pid, 3 * LPF, 0.15 * lp * g)
        gm = {"MO": 0.03, "MI": 0.08, "CI": 0.35, "CO": 0.15}[loc]
        add(pid, GMF, gm * g)

    hf = {loc: dict(noise_g=U(0.06, 0.09), gmf_g={"MO": 0.015, "MI": 0.04, "CI": 0.40, "CO": 0.18}[loc],
                    impact=None) for loc in ("MO", "MI", "CI", "CO")}
    floor_gain = 1.0

    pts = {p[0]: p for p in POINTS}

    if cls == "UNBALANCE":           # motor rotor, gaya sentrifugal 1X radial
        A = 2.5 + 5.5 * s
        for pid, loc, d, _ in POINTS:
            gain = {"MO": 1.0, "MI": 0.9, "CI": 0.35, "CO": 0.15}[loc] * {"H": 1.0, "V": 0.65, "A": 0.18}[d]
            p1 = (th + {"H": 0, "V": -90, "A": 30}[d] + (U(-20, 20) if loc == "MI" else 0)) % 360
            comps[pid] = [c for c in comps[pid] if abs(c[0] - f1) > 1e-6]
            ph1[pid] = p1
            add(pid, f1, A * gain * U(0.9, 1.1), p1)

    elif cls == "MISALIGNMENT":      # kopling motor-gear: 1X & 2X, aksial tinggi, fase 180 deg
        A1, A2 = 1.5 + 3.5 * s, 1.5 + 4.5 * s
        for pid, loc, d, _ in POINTS:
            near = {"MO": 0.4, "MI": 1.0, "CI": 0.9, "CO": 0.3}[loc]
            dg = {"H": 0.85, "V": 0.6, "A": 1.15}[d]
            p1 = (th + (0 if loc in ("MO", "MI") else 180) + {"H": 0, "V": -90, "A": 0}[d] + U(-12, 12)) % 360
            comps[pid] = [c for c in comps[pid] if abs(c[0] - f1) > 1e-6 and abs(c[0] - 2 * f1) > 1e-6]
            ph1[pid] = p1
            add(pid, f1, A1 * near * dg * U(0.85, 1.15), p1)
            add(pid, 2 * f1, A2 * near * dg * U(0.85, 1.15))
            add(pid, 3 * f1, 0.3 * A2 * near * dg * U(0.6, 1.2))

    elif cls == "LOOSENESS":         # kekenduran tipe C di dudukan motor: banyak harmonik, subharmonik
        A0 = 1.4 + 3.2 * s
        floor_gain = 1.6
        for pid, loc, d, _ in POINTS:
            gain = {"MO": 1.0, "MI": 0.8, "CI": 0.25, "CO": 0.1}[loc] * {"H": 0.55, "V": 1.0, "A": 0.3}[d]
            comps[pid] = [c for c in comps[pid] if all(abs(c[0] - h * f1) > 1e-6 for h in range(1, 4))]
            p1 = rng.uniform(0, 360)  # fase tidak stabil
            ph1[pid] = p1
            for h in range(1, 11):
                add(pid, h * f1, A0 * gain * (0.88 ** (h - 1)) * U(0.5, 1.2), p1 if h == 1 else None)
            for h in (0.5, 1.5, 2.5, 3.5):
                add(pid, h * f1, 0.3 * A0 * gain * U(0.4, 1.1))
        for loc in ("MO", "MI"):
            hf[loc]["noise_g"] *= 1.5

    elif cls in ("BEARING_OUTER_RACE", "BEARING_INNER_RACE"):   # bearing motor sisi DE (lihat MODELS)
        outer = cls == "BEARING_OUTER_RACE"
        fd = k["BPFO"] if outer else k["BPFI"]
        Ab = 0.25 + 1.0 * s
        floor_gain = 1.0 + 0.8 * s
        for pid, loc, d, _ in POINTS:
            gain = {"MO": 0.25, "MI": 1.0, "CI": 0.2, "CO": 0.05}[loc] * {"H": 1.0, "V": 1.1, "A": 0.5}[d]
            for h in range(1, 5):
                add(pid, h * fd, Ab * gain * (0.75 ** (h - 1)) * U(0.7, 1.2))
                if not outer:
                    for sb in (-1, 1):
                        add(pid, h * fd + sb * f1, 0.45 * Ab * gain * (0.75 ** (h - 1)) * U(0.6, 1.2))
        imp = 2.5 + 12.0 * s
        for loc, g in (("MI", 1.0), ("MO", 0.25), ("CI", 0.15)):
            hf[loc]["impact"] = dict(f=fd, amp_g=imp * g, mod_f1=(not outer), f1=f1)
            hf[loc]["noise_g"] *= 1.0 + 1.5 * s * g

    elif cls == "GEAR_WEAR":         # aus gigi gear step-up: GMF + sideband 1X bull & 1X pinion
        Ag = 1.0 + 2.8 * s
        for pid, loc, d, _ in POINTS:
            gain = {"MO": 0.05, "MI": 0.25, "CI": 1.0, "CO": 0.45}[loc] * {"H": 1.0, "V": 0.85, "A": 0.7}[d]
            comps[pid] = [c for c in comps[pid] if abs(c[0] - GMF) > 1e-6]
            add(pid, GMF, Ag * gain * U(0.85, 1.15))
            for n in (1, 2, 3):
                for sb in (-1, 1):
                    add(pid, GMF + sb * n * f1, Ag * gain * 0.45 * (0.7 ** (n - 1)) * U(0.6, 1.2))
            for sb in (-1, 1):
                add(pid, GMF + sb * fm, Ag * gain * 0.3 * U(0.6, 1.2))
            add(pid, fm, 0.4 * Ag * gain * U(0.6, 1.2))
        hf["CI"]["gmf_g"] = 0.40 + 2.6 * s
        hf["CO"]["gmf_g"] = 0.2 + 1.3 * s
        hf["MI"]["gmf_g"] = 0.08 + 0.6 * s
        hf["CI"]["gear_sb"] = (f1, fm, 0.5)

    elif cls == "AIREND_ROTOR_LOBE":  # keausan/kontak rotor screw: lobe pass & harmonik naik
        Al = 2.0 + 5.0 * s
        floor_gain = 1.0 + 0.5 * s
        for pid, loc, d, _ in POINTS:
            gain = {"MO": 0.08, "MI": 0.18, "CI": 0.85, "CO": 1.0}[loc] * {"H": 1.0, "V": 0.85, "A": 0.6}[d]
            comps[pid] = [c for c in comps[pid] if all(abs(c[0] - h * LPF) > 1e-6 for h in (1, 2, 3))
                          and abs(c[0] - fm) > 1e-6 and abs(c[0] - ff) > 1e-6]
            add(pid, LPF, Al * gain * U(0.85, 1.15))
            add(pid, 2 * LPF, 0.5 * Al * gain * U(0.7, 1.2))
            add(pid, 3 * LPF, 0.25 * Al * gain * U(0.6, 1.2))
            add(pid, 4 * LPF, 0.12 * Al * gain * U(0.5, 1.2))
            for sb in (-1, 1):
                add(pid, LPF + sb * fm, 0.3 * Al * gain * U(0.5, 1.2))
            add(pid, fm, (0.8 + 2.0 * s) * gain * U(0.8, 1.2))
            add(pid, ff, (0.4 + 1.0 * s) * gain * U(0.8, 1.2))
        hf["CI"]["noise_g"] *= 1.0 + s; hf["CO"]["noise_g"] *= 1.0 + 1.2 * s

    elif cls == "ELECTRICAL_2FL":    # eksentrisitas celah udara / stator: 2xFL dominan
        Ae = 1.5 + 4.0 * s
        slip_f = F_LINE / (POLES / 2) - f1
        fp = POLES * slip_f                     # pole pass frequency
        for pid, loc, d, _ in POINTS:
            gain = {"MO": 0.9, "MI": 1.0, "CI": 0.2, "CO": 0.08}[loc] * {"H": 1.0, "V": 0.8, "A": 0.3}[d]
            comps[pid] = [c for c in comps[pid] if abs(c[0] - k["FL2"]) > 1e-6]
            add(pid, k["FL2"], Ae * gain * U(0.9, 1.1))
            add(pid, 2 * k["FL2"], 0.2 * Ae * gain * U(0.6, 1.2))
            for sb in (-1, 1):
                add(pid, f1 + sb * fp, 0.12 * Ae * gain * U(0.5, 1.2))

    return comps, hf, ph1, floor_gain


# ---------------------------------------------------------------- sinyal
def velocity_waveform(comp_list, n_total, floor_gain):
    t = np.arange(n_total) / FS_V
    x = np.zeros(n_total)
    for f, a, ph in comp_list:
        x += a * math.sqrt(2) * np.cos(2 * np.pi * f * t - np.radians(ph))
    # lantai derau: lowpass (dominan di frekuensi rendah) + putih
    w = rng.standard_normal(n_total)
    b, a_ = signal.butter(1, 60 / (FS_V / 2))
    x += floor_gain * (0.18 * signal.lfilter(b, a_, w) * 4 + 0.012 * rng.standard_normal(n_total))
    return x


def avg_spectrum(x, n_block, n_avg, fs):
    win = np.hanning(n_block)
    acc = None
    for i in range(n_avg):
        seg = x[i * n_block:(i + 1) * n_block]
        X = np.abs(np.fft.rfft((seg - seg.mean()) * win)) * 2 / win.sum() / math.sqrt(2)
        acc = X ** 2 if acc is None else acc + X ** 2
    spec = np.sqrt(acc / n_avg)
    f = np.fft.rfftfreq(n_block, 1 / fs)
    lines = int(n_block / 2.56)
    return f[:lines + 1], spec[:lines + 1]


def overall_rms(f, spec, lo, hi, enbw=1.5):
    m = (f >= lo) & (f <= hi)
    return math.sqrt(np.sum(spec[m] ** 2) / enbw)


def peak_at(f, spec, f0, nbin=1):
    if f0 <= 0 or f0 >= f[-1]:
        return 0.0
    df = f[1] - f[0]
    i = int(round(f0 / df))
    return float(spec[max(i - nbin, 0):i + nbin + 1].max())


def hf_accel(comp_list, hfcfg, k):
    """Akselerasi (g) fs 25.6 kHz untuk overall g, kurtosis, crest factor & PeakVue."""
    t = np.arange(N_HF) / FS_HF
    x = hfcfg["noise_g"] * rng.standard_normal(N_HF)
    # komponen kecepatan -> akselerasi (g): a = v*2*pi*f
    for f, a, ph in comp_list:
        if 50 < f < 1000:   # GMF & sideband diwakili gmf_g/gear_sb (hindari hitung ganda)
            ag = a * 1e-3 * 2 * np.pi * f / 9.80665
            x += ag * math.sqrt(2) * np.cos(2 * np.pi * f * t - np.radians(ph))
    g = hfcfg["gmf_g"]
    GMF = k["GMF"]
    for mult, amp in ((1, g), (2, 0.5 * g), (3, 0.2 * g)):
        x += amp * math.sqrt(2) * np.cos(2 * np.pi * mult * GMF * t + rng.uniform(0, 6.28))
    if "gear_sb" in hfcfg:   # modulasi amplitudo GMF oleh 1X bull & pinion
        f1, fm, m = hfcfg["gear_sb"]
        mod = 1 + m * (0.6 * np.cos(2 * np.pi * f1 * t) + 0.4 * np.cos(2 * np.pi * fm * t))
        x += g * math.sqrt(2) * (mod - 1) * np.cos(2 * np.pi * GMF * t)
    imp = hfcfg["impact"]
    if imp:
        period = 1.0 / imp["f"]
        tk = rng.uniform(0, period)
        zeta = 0.04
        n_ring = int(FS_HF * 8 / (zeta * 2 * np.pi * RES_HZ))
        tr = np.arange(n_ring) / FS_HF
        ring = np.exp(-zeta * 2 * np.pi * RES_HZ * tr) * np.sin(2 * np.pi * RES_HZ * tr)
        while tk < N_HF / FS_HF:
            amp = imp["amp_g"] * rng.uniform(0.6, 1.0)
            if imp["mod_f1"]:   # cacat inner race keluar-masuk zona beban tiap putaran
                amp *= 0.55 + 0.45 * math.cos(2 * np.pi * imp["f1"] * tk)
            i0 = int(tk * FS_HF)
            seg = ring[:max(0, min(n_ring, N_HF - i0))]
            x[i0:i0 + len(seg)] += amp * seg
            tk += period * (1 + rng.normal(0, 0.008))   # slip elemen gelinding
    return x


_sos_pv = signal.butter(4, PV_HP / (FS_HF / 2), "highpass", output="sos")


def peakvue(x):
    y = np.abs(signal.sosfiltfilt(_sos_pv, x))
    pv = y.reshape(-1, PV_DEC).max(axis=1)        # peak-hold & decimate -> 2560 Hz
    fs_pv = FS_HF / PV_DEC
    win = np.hanning(len(pv))
    X = np.abs(np.fft.rfft((pv - pv.mean()) * win)) * 2 / win.sum()   # g peak
    f = np.fft.rfftfreq(len(pv), 1 / fs_pv)
    return pv, f[:PV_LINES + 1], X[:PV_LINES + 1]


def iso_zone(v):
    a, b, c = ISO_LIMITS
    return "A" if v <= a else "B" if v <= b else "C" if v <= c else "D"


# ---------------------------------------------------------------- ekspor teks gaya CSI
def csi_header(pid, desc, date, meas_type, units, extra, rpm, label):
    lines = [
        "AMS Machinery Manager - Data Export (SIMULATED, CSI 2140 style)",
        "Database      : SIM_AI_INSTRUMENTASI",
        "Area          : COMPRESSOR HOUSE",
        f"Equipment     : AC-01  Ingersoll-Rand {MODEL}-LV screw compressor {CFG['kw']} kW",
        f"Point         : {pid}  {desc}",
        f"Meas. Date    : {date}",
        f"Meas. Type    : {meas_type}",
        f"Units         : {units}",
        f"Speed (RPM)   : {rpm:.1f}",
    ] + extra + [
        f"Sim. Label    : {label}   (label simulasi, tidak ada di ekspor CSI asli)",
        "-" * 60,
    ]
    return "\n".join(lines) + "\n"


def write_xy(path, header, colnames, xs, ys, fmt):
    with open(path, "w") as fh:
        fh.write(header)
        fh.write(",".join(colnames) + "\n")
        for a, b in zip(xs, ys):
            fh.write(fmt % (a, b) + "\n")


# ---------------------------------------------------------------- main
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    raw_dir = os.path.join(OUT_DIR, "raw_CSI_export")
    rows, spec_1600, meta = [], [], []
    base_date = np.datetime64("2026-01-05T08:00")
    sid = 0
    for ci, cls in enumerate(CLASSES):
        for n in range(N_PER_CLASS):
            sid += 1
            s = 0.0 if cls == "NORMAL" else float(rng.uniform(0.3, 1.0))
            rpm = U(*RPM_RANGE)
            k = kinematics(rpm)
            date = base_date + np.timedelta64(int(rng.integers(0, 330 * 24 * 60)), "m")
            date_s = pd.Timestamp(date).strftime("%d-%b-%Y %H:%M:%S")
            comps, hf, ph1, fg = build_components(cls, s, k, U(0, 360))
            export = (n == 0)
            if export:
                cdir = os.path.join(raw_dir, f"{ci}_{cls}")
                os.makedirs(cdir, exist_ok=True)
            hf_cache = {}
            for pid, loc, d, desc in POINTS:
                xv = velocity_waveform(comps[pid], N_V * AVG_V, fg)
                f, sp = avg_spectrum(xv, N_V, AVG_V, FS_V)
                ov = overall_rms(f, sp, 10, 1000)
                # spektrum 1600 lines (peak-hold per 4 bin) untuk file .mat
                sp16 = np.concatenate([[sp[0]], sp[1:6401].reshape(1600, 4).max(axis=1)])
                spec_1600.append(sp16.astype(np.float32))
                # akselerasi HF: satu sinyal per lokasi radial (H) dipakai juga untuk V/A dgn skala
                if loc not in hf_cache:
                    xa = hf_accel(comps[pid], hf[loc], k)
                    hf_cache[loc] = xa
                dscale = {"H": 1.0, "V": 1.08, "A": 0.6}[d]
                xa = hf_cache[loc] * dscale
                acc_rms = float(np.sqrt(np.mean(xa ** 2)))
                acc_cf = float(np.max(np.abs(xa)) / acc_rms)
                acc_ku = float(kurtosis(xa, fisher=False))
                pv_pk = pv_bpfo = pv_bpfi = np.nan
                if loc in PV_POINTS and d == "H":
                    pv, fpv, spv = peakvue(hf_cache[loc])
                    hf_cache[loc + "_pv"] = (pv, fpv, spv)
                if loc in PV_POINTS:
                    pv, fpv, spv = hf_cache[loc + "_pv"]
                    pv_pk = float(pv.max())
                    pv_bpfo = peak_at(fpv, spv, k["BPFO"], 1)
                    pv_bpfi = peak_at(fpv, spv, k["BPFI"], 1)
                f1 = k["f1"]
                sb_list = [k["GMF"] + sgn * nn * f1 for nn in (1, 2) for sgn in (-1, 1)]
                row = dict(
                    sample_id=sid, route_date=date_s, condition=cls, condition_id=ci,
                    severity=round(s, 3), point=pid, location=loc, direction=d,
                    rpm=round(rpm, 1), f1_Hz=round(f1, 3),
                    overall_vel_mm_s_rms=round(ov, 3), iso10816_zone=iso_zone(ov),
                    a_0p5X=peak_at(f, sp, 0.5 * f1), a_1X=peak_at(f, sp, f1), a_2X=peak_at(f, sp, 2 * f1),
                    a_3X=peak_at(f, sp, 3 * f1), a_4X=peak_at(f, sp, 4 * f1), a_5X=peak_at(f, sp, 5 * f1),
                    a_6to10X_rss=math.sqrt(sum(peak_at(f, sp, h * f1) ** 2 for h in range(6, 11))),
                    a_1p5X_2p5X_rss=math.sqrt(peak_at(f, sp, 1.5 * f1) ** 2 + peak_at(f, sp, 2.5 * f1) ** 2),
                    a_2FL_100Hz=peak_at(f, sp, k["FL2"]),
                    a_BPFO_DE=peak_at(f, sp, k["BPFO"]), a_BPFI_DE=peak_at(f, sp, k["BPFI"]),
                    a_male_1X=peak_at(f, sp, k["fm"]), a_female_1X=peak_at(f, sp, k["ff"]),
                    a_LPF=peak_at(f, sp, k["LPF"]), a_2LPF=peak_at(f, sp, 2 * k["LPF"]),
                    a_GMF=peak_at(f, sp, k["GMF"]),
                    a_GMF_sideband_rss=math.sqrt(sum(peak_at(f, sp, x) ** 2 for x in sb_list)),
                    phase_1X_deg=round((ph1[pid] + rng.normal(0, 4)) % 360, 1),
                    acc_overall_g_rms=round(acc_rms, 4), acc_crest_factor=round(acc_cf, 2),
                    acc_kurtosis=round(acc_ku, 2),
                    peakvue_g_pk=pv_pk, peakvue_BPFO_g=pv_bpfo, peakvue_BPFI_g=pv_bpfi,
                )
                rows.append(row)
                meta.append((sid, ci, pid))
                if export:
                    lab = f"{cls} (severity {s:.2f})"
                    hdr = csi_header(pid, desc, date_s, "Spectrum (velocity)", "mm/s RMS",
                                     [f"Fmax (Hz)     : {FMAX_V:.0f}", f"Lines         : {LINES_V}",
                                      f"Resolution    : {f[1]:.4f} Hz", f"Averages      : {AVG_V}",
                                      "Window        : Hanning", f"Overall       : {ov:.3f} mm/s RMS (10-1000 Hz)"],
                                     rpm, lab)
                    write_xy(os.path.join(cdir, f"{pid}_spectrum.csv"), hdr, ["Frequency_Hz", "Amplitude_mm_s_RMS"],
                             f, sp, "%.4f,%.5f")
                    if d == "H" and loc in ("MI", "CI"):
                        tw = np.arange(N_V) / FS_V
                        hdr = csi_header(pid, desc, date_s, "Waveform (velocity)", "mm/s",
                                         [f"Sample rate   : {FS_V:.0f} Hz", f"Samples       : {N_V}"], rpm, lab)
                        write_xy(os.path.join(cdir, f"{pid}_waveform.csv"), hdr, ["Time_s", "Velocity_mm_s"],
                                 tw, xv[:N_V], "%.6f,%.5f")
                    if loc in PV_POINTS and d == "H":
                        pv, fpv, spv = hf_cache[loc + "_pv"]
                        pid_pv = PV_POINTS[loc]
                        common = [f"High-pass     : {PV_HP:.0f} Hz", f"Fmax (Hz)     : {FS_HF / PV_DEC / 2.56:.0f}",
                                  f"Lines         : {PV_LINES}"]
                        hdr = csi_header(pid_pv, desc.replace("Horizontal", "PeakVue"), date_s,
                                         "PeakVue Spectrum", "g Peak", common, rpm, lab)
                        write_xy(os.path.join(cdir, f"{pid_pv}_peakvue_spectrum.csv"), hdr,
                                 ["Frequency_Hz", "Amplitude_g_pk"], fpv, spv, "%.4f,%.5f")
                        tp = np.arange(len(pv)) / (FS_HF / PV_DEC)
                        hdr = csi_header(pid_pv, desc.replace("Horizontal", "PeakVue"), date_s,
                                         "PeakVue Waveform", "g", common, rpm, lab)
                        write_xy(os.path.join(cdir, f"{pid_pv}_peakvue_waveform.csv"), hdr,
                                 ["Time_s", "Accel_g"], tp, pv, "%.6f,%.5f")
        print(f"{cls:22s} selesai")

    df = pd.DataFrame(rows)
    num = [c for c in df.columns if c.startswith("a_")]
    df[num] = df[num].round(4)
    df.to_csv(os.path.join(OUT_DIR, f"{MODEL}LV_CSI_features.csv"), index=False)

    f16 = np.concatenate([[0.0], np.arange(1, 1601) * (FMAX_V / 1600)])
    m = np.array(meta, dtype=object)
    sio.savemat(os.path.join(OUT_DIR, f"{MODEL}LV_CSI_spectra_1600L.mat"), dict(
        spectra=np.vstack(spec_1600), freq_Hz=f16,
        sample_id=m[:, 0].astype(np.int32), condition_id=m[:, 1].astype(np.int32),
        point=np.array(m[:, 2], dtype="U3"), class_names=np.array(CLASSES, dtype=object),
        note="SIMULATED CSI-style velocity spectra, mm/s RMS, Fmax 2000 Hz, 1600 lines (peak-hold of 6400-line spectra)"),
        do_compression=True)
    print("rows:", len(df))


if __name__ == "__main__":
    main()
