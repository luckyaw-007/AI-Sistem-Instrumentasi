"""
Dashboard Streamlit - Sistem Diagnosis Cerdas Getaran Kompresor Screw IR M200-LV / M250-LV
Fuzzy logic (Mamdani) + Jaringan Syaraf Tiruan, data gaya Emerson CSI 2140.

Jalankan lokal :  streamlit run app.py
"""
import glob
import io
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

import core

BLUE, INK, INK2, GRID, MARK = "#257de0", "#191919", "#666666", "#e6e6e6", "#8c8c8c"
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.titlecolor": INK, "axes.spines.top": False,
                     "axes.spines.right": False})

st.set_page_config(page_title="Diagnosis Getaran Kompresor IR", layout="wide")


# ================================================================ cache
@st.cache_data(show_spinner="Menyiapkan dataset...")
def get_dataset():
    return core.load_machine_dataset()


@st.cache_resource(show_spinner="Melatih JST...")
def get_ann_full():
    df = get_dataset()
    return core.build_ann().fit(df[core.FEATURE_NAMES], df.condition)


@st.cache_data(show_spinner="Mengevaluasi model...")
def get_performance(seed: int, hidden: int):
    df = get_dataset()
    tr, te = core.train_test_split_by_sample(df, 0.3, seed)
    ann = core.build_ann((hidden,)).fit(tr[core.FEATURE_NAMES], tr.condition)
    p_ann = ann.predict(te[core.FEATURE_NAMES])
    p_fz = [core.fuzzy_diagnose(r)["prediction"] for r in te[core.FEATURE_NAMES].to_dict("records")]
    res = {"JST": core.evaluate(te.condition, p_ann), "Fuzzy": core.evaluate(te.condition, p_fz)}

    rob = []
    rng = np.random.default_rng(seed)
    X = te[core.FEATURE_NAMES].copy()
    # 1) tanpa PeakVue
    Xn = X.copy()
    Xn[["pv_pk", "pv_bpfo", "pv_bpfi"]] = np.nan
    rob.append(("Tanpa data PeakVue", Xn, te.condition))
    # 2) derau multiplikatif pada fitur
    for lvl in (0.2, 0.4):
        Xd = X * rng.lognormal(0, lvl, X.shape)
        rob.append((f"Derau fitur +/-{int(lvl * 100)}%", Xd, te.condition))
    rows = []
    for name, Xr, y in rob:
        fz = [core.fuzzy_diagnose(r)["prediction"] for r in Xr.to_dict("records")]
        rows.append(dict(Skenario=name, Fuzzy=core.evaluate(y, fz)["accuracy"],
                         JST=core.evaluate(y, ann.predict(Xr))["accuracy"]))
    # 3) generalisasi antar mesin
    a, b = df[df.machine == "M200-LV"], df[df.machine == "M250-LV"]
    ann_x = core.build_ann((hidden,)).fit(a[core.FEATURE_NAMES], a.condition)
    fz_b = [core.fuzzy_diagnose(r)["prediction"] for r in b[core.FEATURE_NAMES].to_dict("records")]
    rows.append(dict(Skenario="Latih M200-LV, uji M250-LV", Fuzzy=core.evaluate(b.condition, fz_b)["accuracy"],
                     JST=core.evaluate(b.condition, ann_x.predict(b[core.FEATURE_NAMES]))["accuracy"]))
    return res, pd.DataFrame(rows), len(tr), len(te)


@st.cache_data
def load_example(machine: str, folder: str):
    base = os.path.join(core.DATA_DIR, "examples", core.MACHINES[machine]["examples"], folder)
    files = sorted(glob.glob(os.path.join(base, "*.csv")))
    return [(os.path.basename(f), open(f, "rb").read()) for f in files]


def example_folders(machine):
    base = os.path.join(core.DATA_DIR, "examples", core.MACHINES[machine]["examples"])
    return sorted(os.listdir(base)) if os.path.isdir(base) else []


# ================================================================ plot helpers
def plot_spectrum(meas, kin, xmax, title, unit_label, conv=None):
    y = conv(meas) if conv else meas.y
    m = meas.x <= xmax
    fig, ax = plt.subplots(figsize=(10, 3.3))
    ax.plot(meas.x[m], y[m], color=BLUE, lw=0.9)
    ymax = float(np.max(y[m])) if m.any() else 1.0
    for lab, fr in core.explain_spectrum_peaks(kin):
        if fr < xmax:
            ax.axvline(fr, color=MARK, lw=0.7, ls=(0, (3, 3)))
            ax.text(fr, ymax * 1.04, lab, rotation=90, fontsize=7, color=INK2, ha="center", va="bottom")
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, ymax * 1.28 if ymax > 0 else 1)
    ax.set_xlabel("Frekuensi (Hz)")
    ax.set_ylabel(unit_label)
    ax.set_title(title, loc="left", fontsize=10)
    ax.grid(color=GRID, lw=0.6)
    fig.tight_layout()
    return fig


def plot_cm(cm, title):
    short = ["NOR", "UNB", "MIS", "LOO", "BRO", "BRI", "GEA", "AIR", "ELE"]
    fig, ax = plt.subplots(figsize=(4.6, 4.1))
    ax.imshow(cm, cmap="Blues")
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            if cm[i, j]:
                ax.text(j, i, int(cm[i, j]), ha="center", va="center", fontsize=8,
                        color="white" if cm[i, j] > cm.max() / 2 else INK)
    ax.set_xticks(range(9), short, rotation=90, fontsize=7)
    ax.set_yticks(range(9), short, fontsize=7)
    ax.set_xlabel("Prediksi")
    ax.set_ylabel("Label sebenarnya")
    ax.set_title(title, loc="left", fontsize=10)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.tight_layout()
    return fig


def plot_membership(key, xval=None):
    sets = core.FUZZY_SETS[key]
    finite = [v for p in sets.values() for v in p if v < core.BIG / 10]
    xmax = max(finite) * 1.6 if finite else 1
    x = np.linspace(0, xmax, 400)
    fig, ax = plt.subplots(figsize=(4.2, 1.9))
    styles = ["-", "--", ":"]
    for (lab, p), ls in zip(sets.items(), styles):
        ax.plot(x, core.trapmf(x, *p), color=BLUE, ls=ls, lw=1.6, label=lab)
    if xval is not None and not np.isnan(xval):
        ax.axvline(min(xval, xmax), color=INK, lw=1)
        ax.text(min(xval, xmax), 1.08, f"{xval:.2f}", ha="center", fontsize=7, color=INK)
    ax.set_ylim(0, 1.2)
    ax.set_xlim(0, xmax)
    ax.set_title(dict(core.MACHINE_FEATURES)[key], loc="left", fontsize=8.5)
    ax.legend(fontsize=7, frameon=False, loc="center right")
    ax.grid(color=GRID, lw=0.5)
    fig.tight_layout()
    return fig


def plot_severity(fz):
    fig, ax = plt.subplots(figsize=(5.8, 2.0))
    for (lab, p), ls in zip(core.SEV_SETS.items(), ["-", "--", ":"]):
        ax.plot(core.SEV_U, core.trapmf(core.SEV_U, *p), color=MARK, ls=ls, lw=1, label=lab)
    ax.fill_between(core.SEV_U, fz["severity_agg"], color=BLUE, alpha=0.35, lw=0)
    if fz["severity_label"] != "-":
        ax.axvline(fz["severity_pct"], color=INK, lw=1.2)
        ax.text(fz["severity_pct"], 1.08, f"centroid {fz['severity_pct']:.0f}%", ha="center", fontsize=7)
    ax.set_ylim(0, 1.25)
    ax.set_xlabel("Tingkat keparahan (%)")
    ax.legend(fontsize=7, frameon=False, loc="upper left", bbox_to_anchor=(1.01, 1.0))
    ax.grid(color=GRID, lw=0.5)
    fig.tight_layout()
    return fig


def plot_points_layout(highlight=None):
    """Skema tampak samping motor - kopling - airend dengan lokasi titik ukur."""
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(9, 3.6))
    ax.set_xlim(0, 680)
    ax.set_ylim(420, 20)
    ax.axis("off")
    box = lambda x, y, w, h, fc: ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=8",
                                                             fc=fc, ec=INK2, lw=0.8))
    box(40, 172, 22, 62, "#f1efe8")
    box(62, 150, 210, 110, "#f1efe8")
    ax.text(167, 196, "Motor induksi", ha="center", va="center", fontsize=10, color=INK)
    ax.text(167, 218, "(kipas di sisi kiri)", ha="center", va="center", fontsize=8, color=INK2)
    ax.plot([272, 312], [205, 205], color=INK2, lw=3)
    box(312, 188, 26, 34, "#f1efe8")
    ax.plot([338, 378], [205, 205], color=INK2, lw=3)
    ax.text(325, 246, "Kopling", ha="center", fontsize=8, color=INK2)
    box(378, 160, 232, 100, "#e1f5ee")
    ax.text(494, 200, "Airend + gear", ha="center", va="center", fontsize=10, color=INK)
    ax.text(494, 222, "rotor screw male/female", ha="center", va="center", fontsize=8, color=INK2)
    ax.plot([30, 640], [272, 272], color=INK2, lw=0.6)
    ax.text(335, 292, "Base / skid kompresor", ha="center", fontsize=8, color=INK2)
    locs = {"MO": (84, 150, "Motor NDE (kipas)"), "MI": (250, 150, "Motor DE (kopling)"),
            "CI": (400, 160, "Airend sisi input"), "CO": (588, 160, "Airend sisi discharge")}
    for code, (x, y, lab) in locs.items():
        on = highlight == code
        ax.plot([x, x], [y - 8, 100], color=MARK, lw=0.6, ls=(0, (3, 3)))
        ax.scatter([x], [y], s=150 if on else 70, color="#D85A30" if on else "#F0997B", ec=INK if on else "none",
                   lw=1.2, zorder=5)
        ax.text(x, 70, code, ha="center", fontsize=11, color=INK, fontweight="bold" if on else "normal")
        ax.text(x, 88, lab, ha="center", fontsize=8, color=INK2)
    ax.annotate("", xy=(60, 355), xytext=(60, 322), arrowprops=dict(arrowstyle="->", color=INK2))
    ax.text(76, 342, "V  vertikal: atas housing bearing", fontsize=8, color=INK2, va="center")
    ax.scatter([300], [338], s=60, facecolors="none", edgecolors=INK2)
    ax.scatter([300], [338], s=6, color=INK2)
    ax.text(314, 342, "H  horizontal: samping housing, tegak lurus poros", fontsize=8, color=INK2, va="center")
    ax.annotate("", xy=(84, 392), xytext=(48, 392), arrowprops=dict(arrowstyle="->", color=INK2))
    ax.text(92, 396, "A  aksial: searah poros", fontsize=8, color=INK2, va="center")
    ax.text(300, 396, "P  PeakVue: di titik H/V terdekat zona beban bearing", fontsize=8, color=INK2, va="center")
    fig.tight_layout()
    return fig


POINT_CODE_MD = """**Cara membaca kode titik ukur** (3 huruf):
huruf 1 = komponen (**M** motor, **C** compressor/airend) - huruf 2 = sisi (**O** outboard, jauh dari kopling;
**I** inboard, dekat kopling) - huruf 3 = arah (**H** horizontal, **V** vertikal, **A** aksial; **P** = PeakVue).
Contoh: `MIH` = motor, sisi kopling, horizontal. Sensor ditempel di housing bearing, sedekat mungkin dengan bearing,
di titik bertanda permanen agar tren konsisten. Susunan unit di lapangan perlu dicocokkan dengan skema ini."""


# ================================================================ sidebar
st.sidebar.title("Pengaturan")
machine = st.sidebar.selectbox("Model kompresor", list(core.MACHINES), index=0)
mode = st.sidebar.radio("Sumber data", ["Contoh dataset simulasi", "Unggah file CSI"])

files, true_label = [], None
if mode == "Contoh dataset simulasi":
    folders = example_folders(machine)
    if folders:
        pick = st.sidebar.selectbox("Contoh kondisi", folders,
                                    format_func=lambda f: core.CLASS_LABEL_ID.get(f.split("_", 1)[1], f))
        files = load_example(machine, pick)
        true_label = pick.split("_", 1)[1]
else:
    up = st.sidebar.file_uploader("File ekspor spektrum / PeakVue (.csv/.txt)", type=["csv", "txt"],
                                  accept_multiple_files=True,
                                  help="Satu file per titik. Nama titik dibaca dari header 'Point : MIH' "
                                       "atau dari nama file, mis. MIH_spectrum.csv, MIP_peakvue_spectrum.csv.")
    files = [(f.name, f.getvalue()) for f in (up or [])]

meas_list, parse_err = [], []
for name, content in files:
    try:
        meas_list.append(core.parse_csi_text(content, name))
    except Exception as e:  # noqa: BLE001
        parse_err.append(f"{name}: {e}")

rpm_files = [m.rpm for m in meas_list if m.rpm]
rpm_default = float(np.median(rpm_files)) if rpm_files else core.MACHINES[machine]["rpm_default"]
rpm = st.sidebar.number_input("Putaran motor (rpm)", 1000.0, 1800.0, round(rpm_default, 1), 0.5,
                              help="Diisi otomatis dari header 'Speed (RPM)' bila ada.")
st.sidebar.caption("Kinematika (rasio gear, jumlah lobe, bearing) masih ASUMSI. Lihat tab Tentang.")

# ================================================================ header
st.title("Sistem Diagnosis Cerdas Getaran Kompresor Screw")
st.caption(f"Ingersoll-Rand {machine} ({core.MACHINES[machine]['kw']} kW) | Fuzzy logic Mamdani + Jaringan Syaraf "
           "Tiruan | Data gaya Emerson CSI 2140. Dataset bawaan adalah DATA SIMULASI.")

tab_diag, tab_perf, tab_fuzzy, tab_about = st.tabs(["Diagnosis", "Kinerja model", "Sistem fuzzy", "Tentang & data"])

# ================================================================ hitung diagnosis
diag, diag_err = None, None
if meas_list:
    try:
        pf, pv, feat, kin, notes = core.features_from_measurements(meas_list, machine, rpm)
        fz = core.fuzzy_diagnose(feat)
        ann = get_ann_full()
        Xone = pd.DataFrame([feat])[core.FEATURE_NAMES]
        proba = pd.Series(ann.predict_proba(Xone)[0], index=ann.classes_).reindex(core.CLASSES).fillna(0)
        diag = dict(pf=pf, pv=pv, feat=feat, kin=kin, notes=notes, fz=fz, proba=proba)
    except ValueError as e:
        diag_err = str(e)

# ================================================================ TAB DIAGNOSIS
with tab_diag:
    for e in parse_err:
        st.error(e)
    if diag_err:
        st.error(diag_err)
    if diag is None:
        st.info("Pilih contoh di panel kiri, atau unggah file ekspor spektrum gaya CSI. "
                "Format file dijelaskan di tab 'Tentang & data'.")
    else:
        pf, feat, kin, fz, proba = diag["pf"], diag["feat"], diag["kin"], diag["fz"], diag["proba"]
        for n in diag["notes"]:
            st.warning(n)
        ann_pred = proba.idxmax()
        vmax = feat["v_overall_max"]
        zone = core.iso_zone(vmax)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Diagnosis fuzzy", core.CLASS_LABEL_ID[fz["prediction"]],
                  f"kekuatan aturan {fz['strength'][fz['prediction']]:.2f}", delta_color="off")
        c2.metric("Diagnosis JST", core.CLASS_LABEL_ID[ann_pred], f"probabilitas {proba.max():.2f}", delta_color="off")
        c3.metric("Tingkat keparahan (fuzzy)",
                  "-" if fz["severity_label"] == "-" else f"{fz['severity_label']} ({fz['severity_pct']:.0f}%)")
        c4.metric("Overall maks / zona ISO 10816-3", f"{vmax:.2f} mm/s", f"Zona {zone}", delta_color="off")

        agree = fz["prediction"] == ann_pred
        msg = (f"**Rekomendasi:** {core.RECOMMEND[fz['prediction']]}  \n"
               f"Zona ISO: {core.ISO_TEXT[zone]}. "
               + ("Fuzzy dan JST sepakat." if agree else "Fuzzy dan JST berbeda pendapat: periksa spektrum secara manual."))
        (st.success if fz["prediction"] == "NORMAL" and agree else st.warning)(msg)
        if true_label:
            st.caption(f"Label sebenarnya contoh simulasi ini: {core.CLASS_LABEL_ID[true_label]}")

        # ---------------- spektrum
        st.subheader("Spektrum")
        spec_pts = [m.point for m in meas_list if m.kind == "spectrum"]
        default_pt = {"UNBALANCE": "MIH", "MISALIGNMENT": "MIA", "LOOSENESS": "MOV", "GEAR_WEAR": "CIH",
                      "AIREND_ROTOR_LOBE": "COH", "ELECTRICAL_2FL": "MIH"}.get(fz["prediction"], "MIH")
        cs1, cs2 = st.columns([1, 3])
        pt = cs1.selectbox("Titik ukur", spec_pts, index=spec_pts.index(default_pt) if default_pt in spec_pts else 0,
                           format_func=lambda p: f"{p} - {core.point_desc(p)}")
        xmax = cs2.select_slider("Rentang frekuensi (Hz)", [200, 400, 1000, 2000],
                                 value=2000 if fz["prediction"] == "GEAR_WEAR" else 1000 if fz["prediction"] == "AIREND_ROTOR_LOBE" else 400)
        mv = next(m for m in meas_list if m.kind == "spectrum" and m.point == pt)
        st.pyplot(plot_spectrum(mv, kin, xmax, f"{pt} ({core.point_desc(pt)}) - spektrum kecepatan", "mm/s RMS",
                                core.to_mm_s_rms))
        with st.expander(f"Posisi titik ukur {pt} di mesin"):
            st.pyplot(plot_points_layout(highlight=pt[:2]))
            st.markdown(POINT_CODE_MD)
        pv_specs = [m for m in meas_list if m.kind == "peakvue_spectrum"]
        if pv_specs:
            pvp = st.selectbox("Titik PeakVue", [m.point for m in pv_specs],
                               index=[m.point for m in pv_specs].index("MIP") if "MIP" in [m.point for m in pv_specs] else 0,
                               format_func=lambda p: f"{p} - {core.point_desc(p)}")
            mp = next(m for m in pv_specs if m.point == pvp)
            st.pyplot(plot_spectrum(mp, kin, 500, f"{pvp} ({core.point_desc(pvp)}) - spektrum PeakVue", "g pk"))
        st.caption("Garis putus-putus: frekuensi kerusakan terhitung dari rpm dan kinematika mesin.")

        # ---------------- detail
        with st.expander("Detail inferensi fuzzy"):
            cA, cB = st.columns([3, 2])
            cA.markdown("**Kekuatan aturan (AND = min, OR = max)**")
            fired = pd.DataFrame(fz["fired"])
            fired["kelas"] = fired["kelas"].map(core.CLASS_LABEL_ID)
            cA.dataframe(fired, hide_index=True)
            strength = pd.Series(fz["strength"]).rename(index=core.CLASS_LABEL_ID).sort_values(ascending=False)
            cB.markdown("**Derajat tiap kelas**")
            cB.dataframe(strength.rename("derajat").round(3))
            ik, iv = fz["severity_indicator"]
            st.markdown(f"**Tingkat keparahan** - indikator: {dict(core.MACHINE_FEATURES)[ik]} = {iv:.2f}; "
                        "defuzzifikasi centroid.")
            st.pyplot(plot_severity(fz))

        with st.expander("Probabilitas JST"):
            pr = proba.rename(index=core.CLASS_LABEL_ID).iloc[::-1]
            figp, axp = plt.subplots(figsize=(6, 2.8))
            axp.barh(pr.index, pr.values, color=BLUE, height=0.6)
            for yi, v in enumerate(pr.values):
                axp.text(v + 0.01, yi, f"{v:.2f}", va="center", fontsize=7, color=INK)
            axp.set_xlim(0, 1.12)
            axp.set_xlabel("Probabilitas")
            axp.grid(axis="x", color=GRID, lw=0.5)
            figp.tight_layout()
            st.pyplot(figp)

        with st.expander("Fitur tingkat mesin & per titik"):
            ft = pd.DataFrame({"Fitur": [d for _, d in core.MACHINE_FEATURES],
                               "Nilai": [feat[k] for k in core.FEATURE_NAMES]})
            st.dataframe(ft.round(3), hide_index=True)
            per = pd.DataFrame(pf).T[["overall_vel_mm_s_rms", "a_1X", "a_2X", "a_2FL_100Hz", "a_LPF", "a_GMF"]]
            per["zona_ISO"] = per.overall_vel_mm_s_rms.map(core.iso_zone)
            per.insert(0, "posisi", [core.point_desc(p) for p in per.index])
            st.dataframe(per.round(3))

        out = dict(machine=machine, rpm=rpm, fuzzy=fz["prediction"], fuzzy_strength=fz["strength"][fz["prediction"]],
                   severity=fz["severity_label"], severity_pct=round(fz["severity_pct"], 1), ann=ann_pred,
                   ann_proba=round(float(proba.max()), 3), iso_zone=zone, **{k: feat[k] for k in core.FEATURE_NAMES})
        st.download_button("Unduh hasil diagnosis (CSV)", pd.DataFrame([out]).to_csv(index=False).encode(),
                           file_name="hasil_diagnosis.csv", mime="text/csv")

# ================================================================ TAB KINERJA
with tab_perf:
    st.markdown("Evaluasi pada dataset simulasi M200-LV + M250-LV (720 pengukuran rute). Data dibagi "
                "70/30 **per rute** (sample_id) dan stratifikasi per kelas.")
    k1, k2 = st.columns(2)
    seed = k1.number_input("Seed pembagian data", 0, 999, 42)
    hidden = k2.slider("Neuron lapisan tersembunyi JST", 4, 64, 16, 4)
    res, rob, ntr, nte = get_performance(int(seed), int(hidden))
    st.caption(f"Data latih: {ntr} rute, data uji: {nte} rute. Fuzzy tidak dilatih (berbasis aturan pakar), "
               "hanya diuji.")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Akurasi fuzzy", f"{res['Fuzzy']['accuracy'] * 100:.1f}%")
    m2.metric("F1-makro fuzzy", f"{res['Fuzzy']['f1_macro']:.3f}")
    m3.metric("Akurasi JST", f"{res['JST']['accuracy'] * 100:.1f}%")
    m4.metric("F1-makro JST", f"{res['JST']['f1_macro']:.3f}")
    g1, g2 = st.columns(2)
    g1.pyplot(plot_cm(res["Fuzzy"]["cm"], "Confusion matrix - Fuzzy"))
    g2.pyplot(plot_cm(res["JST"]["cm"], "Confusion matrix - JST"))
    st.subheader("Uji ketahanan")
    rob_show = rob.copy()
    for c in ("Fuzzy", "JST"):
        rob_show[c] = rob_show[c].map(lambda v: f"{v * 100:.1f}%")
    st.dataframe(rob_show, hide_index=True)
    st.info("Akurasi sangat tinggi wajar untuk data simulasi yang polanya bersih. Akurasi di mesin nyata hampir "
            "pasti lebih rendah, jadi validasi dengan data lapangan tetap diperlukan.")

# ================================================================ TAB FUZZY
with tab_fuzzy:
    st.markdown("Sistem fuzzy memakai **13 variabel masukan** tingkat mesin, fungsi keanggotaan trapesium, "
                "operator AND = min / OR = max, dan **defuzzifikasi centroid** untuk tingkat keparahan.")
    st.subheader("Basis aturan")
    st.dataframe(pd.DataFrame([{"Kelas": core.CLASS_LABEL_ID[c], "Aturan": core.RULE_TEXT[c]} for c in core.CLASSES]),
                 hide_index=True)
    st.subheader("Fungsi keanggotaan masukan")
    cur = diag["feat"] if diag else {}
    keys = list(core.FUZZY_SETS)
    for i in range(0, len(keys), 3):
        cols = st.columns(3)
        for col, k in zip(cols, keys[i:i + 3]):
            col.pyplot(plot_membership(k, cur.get(k) if cur else None))
    st.caption("Garis hitam vertikal: nilai fitur dari data yang sedang didiagnosis.")

# ================================================================ TAB TENTANG
with tab_about:
    st.subheader("Posisi titik ukur")
    st.pyplot(plot_points_layout())
    st.markdown(POINT_CODE_MD)
    st.dataframe(pd.DataFrame([{"Kode": p, "Posisi": core.point_desc(p)} for p in core.POINTS + list(core.PV_POINTS)]),
                 hide_index=True)
    st.subheader("Tentang data")
    st.warning("Dataset bawaan dan contoh di aplikasi ini adalah **data simulasi** (sintetis) yang dibangkitkan dari "
               "model fisika getaran. Bukan hasil pengukuran alat CSI pada kompresor nyata.")
    st.markdown("**Asumsi kinematika** (ganti di `core.MACHINES` dengan data nameplate/drawing asli):")
    kin_d = core.kinematics(machine, rpm)
    st.dataframe(pd.DataFrame([
        ("Putaran motor 1X", f"{kin_d['f1']:.2f} Hz ({rpm:.0f} rpm)"),
        ("Gear bull / pinion", f"{core.MACHINES[machine]['z_bull']} / {core.MACHINES[machine]['z_pinion']} gigi"),
        ("1X rotor male / female", f"{kin_d['fm']:.2f} / {kin_d['ff']:.2f} Hz"),
        ("Lobe pass (4 lobe male)", f"{kin_d['LPF']:.2f} Hz"),
        ("GMF", f"{kin_d['GMF']:.1f} Hz"),
        ("Bearing motor DE", f"{core.MACHINES[machine]['brg_de'][0]}: BPFO {kin_d['BPFO']:.1f} Hz, BPFI {kin_d['BPFI']:.1f} Hz"),
        ("2 x frekuensi jala-jala", "100 Hz"),
    ], columns=["Parameter", "Nilai"]), hide_index=True)
    st.markdown("""
**Format file yang diterima**
- Satu file per titik ukur: spektrum kecepatan (`MOH`, `MOV`, `MOA`, `MIH`, `MIV`, `MIA`, `CIH`, `CIV`, `CIA`, `COH`, `COV`),
  spektrum PeakVue (`MOP`, `MIP`, `CIP`) dan opsional waveform PeakVue.
- Header gaya AMS (`Point : MIH`, `Speed (RPM) : 1484`, `Units : mm/s RMS`, `Meas. Type : Spectrum`) diakhiri baris
  `-----`, lalu dua kolom: frekuensi (Hz) dan amplitudo. CSV dua kolom polos juga diterima, asalkan nama file
  diawali ID titik (mis. `MIH_spectrum.csv`, `MIP_peakvue_spectrum.csv`).
- Satuan kecepatan: mm/s atau in/s, RMS atau Peak (dikonversi otomatis bila tertulis di header `Units`).

**Rujukan metode:** ISO 10816-3 (zona A-D, grup 2, pondasi rigid); Romahadi dkk., SINERGI 2021 (JST untuk diagnosis
spektrum) dan 2024 (fuzzy untuk unbalance & misalignment).
""")
    ex = load_example(machine, example_folders(machine)[0]) if example_folders(machine) else []
    mih = next((c for n, c in ex if n.startswith("MIH_spectrum")), None)
    if mih:
        st.download_button("Unduh contoh file format (MIH_spectrum.csv)", mih, file_name="MIH_spectrum.csv",
                           mime="text/csv")
