"""
Modul inti sistem diagnosis kompresor screw IR M200-LV / M250-LV.
Tidak bergantung pada Streamlit sehingga bisa diuji / dipakai di notebook.

Isi:
  - kinematika mesin & frekuensi cacat
  - parser file ekspor teks gaya CSI/AMS (dan CSV dua kolom biasa)
  - ekstraksi fitur per titik ukur (identik dengan generator dataset)
  - agregasi fitur tingkat mesin
  - sistem fuzzy (inferensi Mamdani, min/max) untuk jenis & tingkat kerusakan
  - JST (MLP scikit-learn) yang dilatih dari dataset simulasi

CATATAN: dataset bawaan adalah DATA SIMULASI, bukan pengukuran nyata.
"""
from __future__ import annotations

import io
import math
import os
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")

CLASSES = ["NORMAL", "UNBALANCE", "MISALIGNMENT", "LOOSENESS",
           "BEARING_OUTER_RACE", "BEARING_INNER_RACE", "GEAR_WEAR",
           "AIREND_ROTOR_LOBE", "ELECTRICAL_2FL"]
CLASS_LABEL_ID = {
    "NORMAL": "Normal",
    "UNBALANCE": "Unbalance (rotor motor)",
    "MISALIGNMENT": "Misalignment (kopling motor-gear)",
    "LOOSENESS": "Mechanical looseness",
    "BEARING_OUTER_RACE": "Bearing motor DE - outer race",
    "BEARING_INNER_RACE": "Bearing motor DE - inner race",
    "GEAR_WEAR": "Keausan gear step-up",
    "AIREND_ROTOR_LOBE": "Masalah rotor airend (lobe pass)",
    "ELECTRICAL_2FL": "Masalah elektrik (2xFL)",
}
RECOMMEND = {
    "NORMAL": "Lanjutkan pemantauan rutin sesuai jadwal rute.",
    "UNBALANCE": "Cek kebersihan/kerusakan kipas & rotor motor; lakukan balancing di tempat (1 atau 2 bidang).",
    "MISALIGNMENT": "Periksa alignment kopling motor-gearbox (laser alignment), cek soft foot dan kondisi elemen kopling.",
    "LOOSENESS": "Periksa baut dudukan motor, soft foot, retak pada base/frame, dan clearance bearing.",
    "BEARING_OUTER_RACE": "Rencanakan penggantian bearing DE; cek pelumasan (grease) dan tren PeakVue mingguan.",
    "BEARING_INNER_RACE": "Rencanakan penggantian bearing DE secepatnya; inner race umumnya berkembang lebih cepat.",
    "GEAR_WEAR": "Analisis oli/partikel keausan, inspeksi gigi gear, cek backlash dan pola kontak.",
    "AIREND_ROTOR_LOBE": "Hubungi servis IR: cek clearance rotor, bearing airend, dan kualitas coolant.",
    "ELECTRICAL_2FL": "Cek keseimbangan tegangan/arus tiga fasa, celah udara (eksentrisitas) dan kondisi belitan stator.",
}

POINTS = ["MOH", "MOV", "MOA", "MIH", "MIV", "MIA", "CIH", "CIV", "CIA", "COH", "COV"]
LOC_DESC = {"MO": "Motor outboard / NDE (sisi kipas)", "MI": "Motor inboard / DE (sisi kopling)",
            "CI": "Compressor inboard (airend sisi input gear)", "CO": "Compressor outboard (airend sisi discharge)"}
DIR_DESC = {"H": "horizontal", "V": "vertikal", "A": "aksial", "P": "PeakVue"}


def point_desc(pid: str) -> str:
    """Contoh: 'MIH' -> 'Motor inboard / DE (sisi kopling) - horizontal'."""
    return f"{LOC_DESC.get(pid[:2], pid[:2])} - {DIR_DESC.get(pid[2:], pid[2:])}"
PV_POINTS = {"MOP": "MO", "MIP": "MI", "CIP": "CI"}

# ---------------------------------------------------------------- mesin
MACHINES = {
    # ASUMSI kinematika (ganti dengan data nameplate/drawing asli bila ada)
    "M200-LV": dict(kw=200, rpm_default=1484.0, z_bull=67, z_pinion=29, lobes=(4, 6),
                    brg_de=("6319", 8, 34.925, 147.5), brg_nde=("6316", 8, 28.575, 125.0),
                    data="features_M200LV.csv", examples="M200LV"),
    "M250-LV": dict(kw=250, rpm_default=1485.0, z_bull=73, z_pinion=29, lobes=(4, 6),
                    brg_de=("6322", 8, 41.275, 175.0), brg_nde=("6319", 8, 34.925, 147.5),
                    data="features_M250LV.csv", examples="M250LV"),
}
F_LINE = 50.0
ISO_LIMITS = (1.4, 2.8, 4.5)   # ISO 10816-3 grup 2, pondasi rigid, mm/s RMS


def brg_factors(n, d, D, alpha_deg=0.0):
    r = d / D * math.cos(math.radians(alpha_deg))
    return dict(BPFO=n / 2 * (1 - r), BPFI=n / 2 * (1 + r), BSF=D / (2 * d) * (1 - r ** 2), FTF=0.5 * (1 - r))


def kinematics(machine: str, rpm: float) -> dict:
    m = MACHINES[machine]
    f1 = rpm / 60.0
    fm = f1 * m["z_bull"] / m["z_pinion"]
    lm, lf = m["lobes"]
    de = brg_factors(*m["brg_de"][1:])
    return dict(f1=f1, fm=fm, ff=fm * lm / lf, LPF=lm * fm, GMF=m["z_bull"] * f1, FL2=2 * F_LINE,
                BPFO=de["BPFO"] * f1, BPFI=de["BPFI"] * f1, BSF=de["BSF"] * f1, FTF=de["FTF"] * f1)


def iso_zone(v: float) -> str:
    a, b, c = ISO_LIMITS
    if v is None or np.isnan(v):
        return "-"
    return "A" if v <= a else "B" if v <= b else "C" if v <= c else "D"


ISO_TEXT = {"A": "A - mesin baru/sangat baik", "B": "B - layak operasi jangka panjang",
            "C": "C - tidak layak jangka panjang, rencanakan perbaikan", "D": "D - berbahaya, dapat merusak mesin",
            "-": "-"}


# ---------------------------------------------------------------- parser
@dataclass
class Measurement:
    point: str               # MIH, MIP, ...
    kind: str                # 'spectrum' | 'peakvue_spectrum' | 'peakvue_waveform' | 'waveform'
    x: np.ndarray            # frekuensi (Hz) atau waktu (s)
    y: np.ndarray            # amplitudo
    units: str = ""
    rpm: float | None = None
    meta: dict = field(default_factory=dict)
    source: str = ""


_POINT_RE = re.compile(r"(?<![A-Za-z])(MO[HVAP]|MI[HVAP]|CI[HVAP]|CO[HV])(?![A-Za-z])", re.I)


def parse_csi_text(content: bytes | str, filename: str = "") -> Measurement:
    """Parser ekspor teks gaya CSI/AMS (header 'Kunci : Nilai' lalu garis '----' dan 2 kolom),
    juga menerima CSV dua kolom polos (nama titik diambil dari nama file, mis. MIH_spectrum.csv)."""
    text = content.decode("utf-8", errors="ignore") if isinstance(content, bytes) else content
    lines = text.splitlines()
    meta, start = {}, 0
    for i, ln in enumerate(lines):
        if ln.strip().startswith("---"):
            start = i + 1
            break
        if ":" in ln and not re.match(r"^\s*[-+0-9.eE]+\s*[,;\t]", ln):
            k, v = ln.split(":", 1)
            meta[k.strip()] = v.strip()
    body = "\n".join(lines[start:])
    fmt_err = ValueError("Format tidak dikenali: setelah header harus ada 2 kolom angka "
                         "(frekuensi/waktu, amplitudo) dipisah koma, titik koma, atau tab.")
    try:
        df = pd.read_csv(io.StringIO(body), sep=None, engine="python")
    except Exception as e:  # noqa: BLE001
        raise fmt_err from e
    if df.shape[1] < 2:
        raise fmt_err
    if not pd.api.types.is_numeric_dtype(df.iloc[:, 0]):   # baris pertama bukan judul kolom -> baca tanpa header
        try:
            df = pd.read_csv(io.StringIO(body), sep=None, engine="python", header=None)
        except Exception as e:  # noqa: BLE001
            raise fmt_err from e
    x = pd.to_numeric(df.iloc[:, 0], errors="coerce").to_numpy()
    y = pd.to_numeric(df.iloc[:, 1], errors="coerce").to_numpy()
    ok = ~(np.isnan(x) | np.isnan(y))
    x, y = x[ok], y[ok]
    if len(x) < 16:
        raise fmt_err
    col0 = str(df.columns[0]).lower()

    mtype = meta.get("Meas. Type", "").lower()
    fname = filename.lower()
    if "peakvue" in mtype or "peakvue" in fname:
        kind = "peakvue_waveform" if ("waveform" in mtype or "waveform" in fname or "time" in col0) else "peakvue_spectrum"
    elif "waveform" in mtype or "waveform" in fname or "time" in col0:
        kind = "waveform"
    else:
        kind = "spectrum"

    pm = _POINT_RE.search(meta.get("Point", "")) or _POINT_RE.search(os.path.basename(filename))
    if not pm:
        raise ValueError(f"Nama titik ukur tidak dikenali pada '{filename}'. "
                         "Gunakan header 'Point : MIH' atau nama file diawali MIH_, MIP_, dst.")
    point = pm.group(1).upper()
    if kind.startswith("peakvue") and point[-1] != "P":
        point = point[:2] + "P"

    rpm = None
    for key in ("Speed (RPM)", "RPM", "Speed"):
        if key in meta:
            try:
                rpm = float(re.findall(r"[-+]?\d*\.?\d+", meta[key])[0])
            except (IndexError, ValueError):
                pass
            break
    units = meta.get("Units", "")
    if not units and len(df.columns) > 1 and not isinstance(df.columns[1], int):
        units = str(df.columns[1])
    return Measurement(point, kind, x, y, units, rpm, meta, filename)


# ---------------------------------------------------------------- fitur per titik
def peak_at(f, spec, f0, nbin=1, min_hz=0.0):
    if f0 is None or f0 <= 0 or f0 >= f[-1]:
        return 0.0
    df = f[1] - f[0]
    nb = max(nbin, int(math.ceil(min_hz / df)) if min_hz > 0 else nbin)
    i = int(round((f0 - f[0]) / df))
    return float(np.max(spec[max(i - nb, 0):i + nb + 1]))


def overall_rms(f, spec, lo=10.0, hi=1000.0, enbw=1.5):
    m = (f >= lo) & (f <= hi)
    return float(math.sqrt(np.sum(spec[m] ** 2) / enbw))


def to_mm_s_rms(meas: Measurement) -> np.ndarray:
    """Konversi satuan spektrum kecepatan ke mm/s RMS (in/s & Peak dideteksi dari header)."""
    u = meas.units.lower()
    y = meas.y.astype(float)
    if "in/s" in u or "ips" in u:
        y = y * 25.4
    if ("pk-pk" in u) or ("p-p" in u):
        y = y / (2 * math.sqrt(2))
    elif re.search(r"\b(pk|peak|0-p|0p)\b", u):
        y = y / math.sqrt(2)
    return y


def spectrum_features(meas: Measurement, kin: dict) -> dict:
    f, sp = meas.x, to_mm_s_rms(meas)
    f1 = kin["f1"]
    pk = lambda fr: peak_at(f, sp, fr)
    sb = [kin["GMF"] + s * n * f1 for n in (1, 2) for s in (-1, 1)]
    return dict(
        overall_vel_mm_s_rms=overall_rms(f, sp),
        a_0p5X=pk(0.5 * f1), a_1X=pk(f1), a_2X=pk(2 * f1), a_3X=pk(3 * f1), a_4X=pk(4 * f1), a_5X=pk(5 * f1),
        a_6to10X_rss=math.sqrt(sum(pk(h * f1) ** 2 for h in range(6, 11))),
        a_1p5X_2p5X_rss=math.sqrt(pk(1.5 * f1) ** 2 + pk(2.5 * f1) ** 2),
        a_2FL_100Hz=pk(kin["FL2"]), a_BPFO_DE=pk(kin["BPFO"]), a_BPFI_DE=pk(kin["BPFI"]),
        a_male_1X=pk(kin["fm"]), a_female_1X=pk(kin["ff"]), a_LPF=pk(kin["LPF"]), a_2LPF=pk(2 * kin["LPF"]),
        a_GMF=pk(kin["GMF"]), a_GMF_sideband_rss=math.sqrt(sum(pk(x) ** 2 for x in sb)),
    )


def peakvue_from_spectrum(meas: Measurement, kin: dict) -> dict:
    f, sp = meas.x, meas.y
    return dict(peakvue_BPFO_g=peak_at(f, sp, kin["BPFO"], 1), peakvue_BPFI_g=peak_at(f, sp, kin["BPFI"], 1))


# ---------------------------------------------------------------- fitur tingkat mesin
MACHINE_FEATURES = [
    ("v_overall_max", "Overall kecepatan maks (mm/s RMS)"),
    ("m_1X_radial", "1X maks titik radial (mm/s)"),
    ("r_2X_1X", "Rasio 2X / 1X"),
    ("r_axial", "Rasio 1X aksial / radial"),
    ("harm", "Harmonik 6-10X + subharmonik (mm/s)"),
    ("fl2", "2xFL 100 Hz maks motor (mm/s)"),
    ("lpf", "Lobe pass maks airend (mm/s)"),
    ("male1x", "1X rotor male maks (mm/s)"),
    ("gmf", "GMF maks (mm/s)"),
    ("gsb", "Sideband GMF (mm/s)"),
    ("pv_pk", "PeakVue maks (g pk)"),
    ("pv_bpfo", "PeakVue di BPFO (g)"),
    ("pv_bpfi", "PeakVue di BPFI (g)"),
]
FEATURE_NAMES = [k for k, _ in MACHINE_FEATURES]


def _nanmax(vals):
    vals = [v for v in vals if v is not None and not (isinstance(v, float) and math.isnan(v))]
    return max(vals) if vals else np.nan


def aggregate_machine(pf: dict[str, dict], pv: dict[str, dict]) -> dict:
    """pf: {titik -> fitur spektrum}, pv: {lokasi MO/MI/CI -> fitur PeakVue}."""
    g = lambda pts, key: _nanmax([pf[p][key] for p in pts if p in pf])
    motor = ["MOH", "MOV", "MOA", "MIH", "MIV", "MIA"]
    radial = ["MOH", "MOV", "MIH", "MIV", "CIH", "CIV"]
    axial = ["MOA", "MIA", "CIA"]
    drive = motor + ["CIH", "CIV", "CIA"]
    airend = ["CIH", "CIV", "CIA", "COH", "COV"]
    one_x_all = g(drive, "a_1X")
    harm_vals = [math.sqrt(pf[p]["a_6to10X_rss"] ** 2 + pf[p]["a_1p5X_2p5X_rss"] ** 2 + pf[p]["a_0p5X"] ** 2)
                 for p in motor if p in pf]
    out = dict(
        v_overall_max=g(list(pf), "overall_vel_mm_s_rms"),
        m_1X_radial=g(radial, "a_1X"),
        r_2X_1X=(g(drive, "a_2X") / one_x_all) if one_x_all and one_x_all > 0 else np.nan,
        r_axial=(g(axial, "a_1X") / g(radial, "a_1X")) if g(radial, "a_1X") and not math.isnan(g(axial, "a_1X")) else np.nan,
        harm=max(harm_vals) if harm_vals else np.nan,
        fl2=g(motor, "a_2FL_100Hz"),
        lpf=g(airend, "a_LPF"),
        male1x=g(airend, "a_male_1X"),
        gmf=g(airend, "a_GMF"),
        gsb=g(airend, "a_GMF_sideband_rss"),
        pv_pk=_nanmax([pv[l].get("peakvue_g_pk", np.nan) for l in pv]),
        pv_bpfo=_nanmax([pv[l].get("peakvue_BPFO_g", np.nan) for l in pv if l in ("MO", "MI")]),
        pv_bpfi=_nanmax([pv[l].get("peakvue_BPFI_g", np.nan) for l in pv if l in ("MO", "MI")]),
    )
    return out


def machine_table_from_features_csv(path: str) -> pd.DataFrame:
    """Bangun tabel fitur tingkat mesin (1 baris per sample_id) dari CSV dataset per titik."""
    df = pd.read_csv(path)
    rows = []
    for sid, grp in df.groupby("sample_id"):
        pf = {r.point: r._asdict() for r in grp.itertuples(index=False)}
        pv = {}
        for r in grp.itertuples(index=False):
            if r.direction == "H" and r.location in ("MO", "MI", "CI") and not pd.isna(r.peakvue_g_pk):
                pv[r.location] = dict(peakvue_g_pk=r.peakvue_g_pk, peakvue_BPFO_g=r.peakvue_BPFO_g,
                                      peakvue_BPFI_g=r.peakvue_BPFI_g)
        feat = aggregate_machine(pf, pv)
        feat.update(sample_id=sid, condition=grp.condition.iloc[0], condition_id=int(grp.condition_id.iloc[0]),
                    severity=float(grp.severity.iloc[0]))
        rows.append(feat)
    return pd.DataFrame(rows)


def features_from_measurements(meas_list: list[Measurement], machine: str, rpm: float):
    """Fitur per titik + fitur mesin dari daftar file yang diunggah/dipilih."""
    kin = kinematics(machine, rpm)
    pf, pv, notes = {}, {}, []
    for m in meas_list:
        if m.kind == "spectrum" and m.point in POINTS:
            pf[m.point] = spectrum_features(m, kin)
        elif m.kind == "peakvue_spectrum" and m.point in PV_POINTS:
            pv.setdefault(PV_POINTS[m.point], {}).update(peakvue_from_spectrum(m, kin))
        elif m.kind == "peakvue_waveform" and m.point in PV_POINTS:
            pv.setdefault(PV_POINTS[m.point], {})["peakvue_g_pk"] = float(np.max(np.abs(m.y)))
    if not pf:
        raise ValueError("Tidak ada spektrum kecepatan yang valid. Unggah minimal satu file spektrum (mis. MIH).")
    missing = [p for p in POINTS if p not in pf]
    if missing:
        notes.append("Titik tanpa data: " + ", ".join(missing) + ". Fitur dihitung dari titik yang ada.")
    if not pv:
        notes.append("Tanpa data PeakVue: deteksi cacat bearing kurang andal.")
    return pf, pv, aggregate_machine(pf, pv), kin, notes


# ---------------------------------------------------------------- FUZZY (Mamdani)
def trapmf(x, a, b, c, d):
    """Fungsi keanggotaan trapesium; a=b atau c=d untuk bahu kiri/kanan."""
    x = np.asarray(x, dtype=float)
    y = np.zeros_like(x)
    if b > a:
        y = np.where((x > a) & (x < b), (x - a) / (b - a), y)
    y = np.where((x >= b) & (x <= c), 1.0, y)
    if d > c:
        y = np.where((x > c) & (x < d), (d - x) / (d - c), y)
    if a == b:
        y = np.where(x <= b, np.where(x >= b, y, 1.0), y)
    if c == d:
        y = np.where(x >= c, 1.0, y)
    return y


BIG = 1e9
# Himpunan fuzzy input: {fitur: {label: (a,b,c,d)}} - batas disusun dari kaidah analisis getaran
# dan disetel terhadap dataset simulasi (lihat dokumentasi).
FUZZY_SETS = {
    "v_overall_max": {"Rendah": (0, 0, 1.4, 2.8), "Sedang": (1.4, 2.8, 2.8, 4.5), "Tinggi": (2.8, 4.5, BIG, BIG)},
    "m_1X_radial":   {"Rendah": (0, 0, 1.2, 2.0), "Tinggi": (1.2, 2.0, BIG, BIG)},
    "r_2X_1X":       {"Rendah": (0, 0, 0.55, 0.8), "Tinggi": (0.55, 0.8, BIG, BIG)},
    "r_axial":       {"Rendah": (0, 0, 0.7, 0.95), "Tinggi": (0.7, 0.95, BIG, BIG)},
    "harm":          {"Rendah": (0, 0, 0.6, 1.2), "Tinggi": (0.6, 1.2, BIG, BIG)},
    "fl2":           {"Rendah": (0, 0, 0.4, 1.0), "Tinggi": (0.4, 1.0, BIG, BIG)},
    "lpf":           {"Rendah": (0, 0, 1.4, 2.5), "Tinggi": (1.4, 2.5, BIG, BIG)},
    "gmf":           {"Rendah": (0, 0, 0.6, 1.2), "Tinggi": (0.6, 1.2, BIG, BIG)},
    "gsb":           {"Rendah": (0, 0, 0.15, 0.5), "Tinggi": (0.15, 0.5, BIG, BIG)},
    "pv_pk":         {"Rendah": (0, 0, 1.8, 3.0), "Tinggi": (1.8, 3.0, BIG, BIG)},
    "pv_bpfo":       {"Rendah": (0, 0, 0.1, 0.3), "Tinggi": (0.1, 0.3, BIG, BIG)},
    "pv_bpfi":       {"Rendah": (0, 0, 0.1, 0.3), "Tinggi": (0.1, 0.3, BIG, BIG)},
}

# Basis aturan: (kelas, [(fitur, label), ...]) -> AND = min.  Beberapa aturan per kelas digabung OR = max.
RULES = [
    ("UNBALANCE",          [("m_1X_radial", "Tinggi"), ("r_2X_1X", "Rendah"), ("r_axial", "Rendah"), ("harm", "Rendah")]),
    ("MISALIGNMENT",       [("m_1X_radial", "Tinggi"), ("r_2X_1X", "Tinggi"), ("harm", "Rendah")]),
    ("MISALIGNMENT",       [("m_1X_radial", "Tinggi"), ("r_axial", "Tinggi"), ("harm", "Rendah")]),
    ("LOOSENESS",          [("harm", "Tinggi")]),
    ("BEARING_OUTER_RACE", [("pv_pk", "Tinggi"), ("pv_bpfo", "Tinggi")]),
    ("BEARING_INNER_RACE", [("pv_pk", "Tinggi"), ("pv_bpfi", "Tinggi")]),
    ("GEAR_WEAR",          [("gmf", "Tinggi"), ("gsb", "Tinggi")]),
    ("AIREND_ROTOR_LOBE",  [("lpf", "Tinggi")]),
    ("ELECTRICAL_2FL",     [("fl2", "Tinggi"), ("harm", "Rendah")]),
]
RULE_TEXT = {
    "UNBALANCE": "IF 1X radial TINGGI AND 2X/1X RENDAH AND aksial/radial RENDAH AND harmonik RENDAH",
    "MISALIGNMENT": "IF 1X TINGGI AND 2X/1X TINGGI AND harmonik RENDAH  OR  IF 1X TINGGI AND aksial/radial TINGGI AND harmonik RENDAH",
    "LOOSENESS": "IF harmonik 6-10X/subharmonik TINGGI",
    "BEARING_OUTER_RACE": "IF PeakVue TINGGI AND PeakVue@BPFO TINGGI",
    "BEARING_INNER_RACE": "IF PeakVue TINGGI AND PeakVue@BPFI TINGGI",
    "GEAR_WEAR": "IF GMF TINGGI AND sideband GMF TINGGI",
    "AIREND_ROTOR_LOBE": "IF lobe pass TINGGI",
    "ELECTRICAL_2FL": "IF 2xFL TINGGI AND harmonik RENDAH",
    "NORMAL": "IF tidak ada aturan kerusakan yang aktif (NOT max aturan kerusakan)",
}

# Keluaran tingkat keparahan (Mamdani + defuzzifikasi centroid), semesta 0-100 %
SEV_U = np.linspace(0, 100, 501)
SEV_SETS = {"Ringan": (0, 0, 20, 45), "Sedang": (25, 45, 55, 75), "Berat": (55, 80, 100, 100)}
# indikator keparahan per jenis kerusakan & himpunan fuzzy masukannya
SEV_INDICATOR = {"BEARING_OUTER_RACE": "pv_pk", "BEARING_INNER_RACE": "pv_pk", "GEAR_WEAR": "gmf"}
SEV_FALLBACK = {"BEARING_OUTER_RACE": "pv_bpfo", "BEARING_INNER_RACE": "pv_bpfi"}
SEV_INPUT_SETS = {
    # overall mm/s RMS: 2,8 / 4,5 / 7,1 = batas zona ISO 10816-3
    "v_overall_max": {"Ringan": (0, 0, 2.8, 4.5), "Sedang": (2.8, 4.5, 5.5, 7.1), "Berat": (5.5, 7.1, BIG, BIG)},
    # PeakVue g pk (heuristik untuk ~1500 rpm, perlu dikalibrasi dengan data lapangan)
    "pv_pk": {"Ringan": (0, 0, 3, 5), "Sedang": (3, 5, 8, 10), "Berat": (8, 10, BIG, BIG)},
    # amplitudo PeakVue di frekuensi cacat (cadangan bila waveform PeakVue tidak ada), g
    "pv_bpfo": {"Ringan": (0, 0, 0.3, 0.6), "Sedang": (0.3, 0.6, 1.0, 1.4), "Berat": (1.0, 1.4, BIG, BIG)},
    "pv_bpfi": {"Ringan": (0, 0, 0.3, 0.6), "Sedang": (0.3, 0.6, 1.0, 1.4), "Berat": (1.0, 1.4, BIG, BIG)},
    # GMF mm/s RMS (heuristik)
    "gmf": {"Ringan": (0, 0, 1.0, 1.8), "Sedang": (1.0, 1.8, 2.5, 3.2), "Berat": (2.5, 3.2, BIG, BIG)},
}


def fuzzify(feat: dict) -> dict:
    mu = {}
    for k, sets in FUZZY_SETS.items():
        x = feat.get(k, np.nan)
        for lab, p in sets.items():
            if x is None or (isinstance(x, float) and math.isnan(x)):
                # data tidak ada -> keanggotaan 'Rendah' = 1 (konservatif: tidak memicu aturan)
                mu[(k, lab)] = 1.0 if lab == "Rendah" else 0.0
            else:
                mu[(k, lab)] = float(trapmf([x], *p)[0])
    return mu


def fuzzy_diagnose(feat: dict) -> dict:
    mu = fuzzify(feat)
    strength = {c: 0.0 for c in CLASSES}
    fired = []
    def _avail(k):
        v = feat.get(k, np.nan)
        return v is not None and not (isinstance(v, float) and math.isnan(v))

    for cls, ants in RULES:
        # anteseden dengan data tidak tersedia diabaikan; aturan tanpa data sama sekali tidak aktif
        av = [a for a in ants if _avail(a[0])]
        w = min(mu[a] for a in av) if av else 0.0
        strength[cls] = max(strength[cls], w)
        fired.append(dict(kelas=cls, aturan=" AND ".join(f"{f} {l}" + ("" if _avail(f) else " (tidak ada data)")
                                                       for f, l in ants), kekuatan=round(w, 3)))
    strength["NORMAL"] = 1.0 - max(v for c, v in strength.items() if c != "NORMAL")
    best = max(strength, key=strength.get)

    # tingkat keparahan: Mamdani 1 masukan, indikator dipilih sesuai jenis kerusakan, defuzzifikasi centroid
    ind_key = SEV_INDICATOR.get(best, "v_overall_max")
    x = feat.get(ind_key, np.nan)
    if (x is None or (isinstance(x, float) and math.isnan(x))) and best in SEV_FALLBACK:
        ind_key = SEV_FALLBACK[best]          # mis. waveform PeakVue tidak ada -> pakai amplitudo PeakVue@BPFO/BPFI
        x = feat.get(ind_key, np.nan)
    x = 0.0 if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)
    agg = np.zeros_like(SEV_U)
    sev_rules = []
    for lab, p in SEV_INPUT_SETS[ind_key].items():
        w = float(trapmf([x], *p)[0])
        sev_rules.append((lab, w))
        agg = np.maximum(agg, np.minimum(w, trapmf(SEV_U, *SEV_SETS[lab])))
    sev = float(np.sum(agg * SEV_U) / np.sum(agg)) if agg.sum() > 0 else 0.0
    sev_label = max(SEV_SETS, key=lambda l: float(trapmf([sev], *SEV_SETS[l])[0]))
    if best == "NORMAL":
        sev, sev_label, agg = 0.0, "-", np.zeros_like(SEV_U)
    return dict(prediction=best, strength=strength, fired=fired, severity_pct=sev, severity_label=sev_label,
                severity_agg=agg, severity_indicator=(ind_key, x), severity_rules=sev_rules, mu=mu)


# ---------------------------------------------------------------- JST
def load_machine_dataset(machines=("M200-LV", "M250-LV")) -> pd.DataFrame:
    frames = []
    for m in machines:
        t = machine_table_from_features_csv(os.path.join(DATA_DIR, MACHINES[m]["data"]))
        t["machine"] = m
        frames.append(t)
    return pd.concat(frames, ignore_index=True)


def _prep(X: pd.DataFrame) -> np.ndarray:
    Z = X[FEATURE_NAMES].astype(float).copy()
    for c in FEATURE_NAMES:
        if not c.startswith("r_"):
            Z[c] = np.log1p(Z[c].clip(lower=0))
    return Z.to_numpy()


def build_ann(hidden=(16,), seed=0):
    from sklearn.impute import SimpleImputer
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import FunctionTransformer, StandardScaler
    return make_pipeline(
        FunctionTransformer(lambda X: _prep(pd.DataFrame(X, columns=FEATURE_NAMES)) if not isinstance(X, pd.DataFrame) else _prep(X)),
        SimpleImputer(strategy="median"), StandardScaler(),
        MLPClassifier(hidden_layer_sizes=hidden, activation="logistic", solver="lbfgs", alpha=1e-3,
                      max_iter=2000, random_state=seed))


def train_test_split_by_sample(df: pd.DataFrame, test_frac=0.3, seed=42):
    """Split stratified per kelas berdasarkan sample_id (tidak ada rute yang bocor ke data uji)."""
    rng = np.random.default_rng(seed)
    test_idx = []
    for (_, _), g in df.groupby(["machine", "condition"]):
        n = max(1, int(round(len(g) * test_frac)))
        test_idx += list(rng.choice(g.index.to_numpy(), n, replace=False))
    test = df.loc[sorted(test_idx)]
    train = df.drop(index=test.index)
    return train, test


def evaluate(y_true, y_pred) -> dict:
    from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
    return dict(accuracy=accuracy_score(y_true, y_pred),
                f1_macro=f1_score(y_true, y_pred, average="macro", labels=CLASSES, zero_division=0),
                cm=confusion_matrix(y_true, y_pred, labels=CLASSES))


def explain_spectrum_peaks(kin: dict) -> list[tuple[str, float]]:
    return [("1X", kin["f1"]), ("2X", 2 * kin["f1"]), ("2xFL", kin["FL2"]), ("1X male", kin["fm"]),
            ("BPFO", kin["BPFO"]), ("BPFI", kin["BPFI"]), ("LPF", kin["LPF"]), ("GMF", kin["GMF"])]
