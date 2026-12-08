"""
CATATAN: skrip versi 1, HANYA untuk bearing SKF 6205 (profil CWRU_6205), tanpa
profil mesin / data lapangan. Untuk mesin lain & data CSI gunakan notebook
FP_Diagnosis_Bearing_Python.ipynb (versi 2).

Implementasi referensi (Python) dari algoritma yang SAMA dengan program MATLAB
(main_bearing_fd.m). Dipakai untuk menyetel parameter dan menghasilkan grafik
& metrik awal laporan, karena MATLAB tidak tersedia di lingkungan penyusunan.

Tahapan:
 1. Simulasi sinyal vibrasi bearing SKF 6205 (model fenomenologis impuls-resonansi)
 2. Ekstraksi 10 fitur (7 domain waktu + 3 indikator spektrum envelope)
 3. JST MLP (1 hidden layer) -> klasifikasi 4 kondisi
 4. FIS Mamdani (27 aturan) -> indeks keparahan 0-100
 5. ANFIS Sugeno orde-1 (hybrid learning) -> estimasi keparahan (pembanding)
"""
import numpy as np, json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import confusion_matrix, accuracy_score, classification_report

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(42)

# ---------------- 1. Parameter bearing & simulasi ----------------
FS, T = 12000, 1.0
N = int(FS * T)
nb, d, Dp = 9, 7.94, 39.04           # SKF 6205-2RS JEM (CWRU drive end)
r = d / Dp
MULT = dict(BPFO=nb / 2 * (1 - r), BPFI=nb / 2 * (1 + r),
            BSF2=Dp / d * (1 - r ** 2), FTF=0.5 * (1 - r))
CLASSES = ["Normal", "Outer Race", "Inner Race", "Ball"]
RPMS = [1797, 1772, 1750, 1730]
A0 = 1.5      # amplitudi impuls maksimum (g) pada severity = 1
BAND = (2000, 5000)


def fault_freqs(rpm):
    fr = rpm / 60
    return fr, {k: v * fr for k, v in MULT.items()}


def simulate(cls, sev, rpm, noise, rng):
    t = np.arange(N) / FS
    fr, ff = fault_freqs(rpm)
    x = (rng.uniform(0.02, 0.05) * np.sin(2 * np.pi * fr * t + rng.uniform(0, 2 * np.pi))
         + rng.uniform(0.01, 0.03) * np.sin(2 * np.pi * 2 * fr * t + rng.uniform(0, 2 * np.pi)))
    x += noise * rng.standard_normal(N)
    if cls > 0:
        f0 = [None, ff["BPFO"], ff["BPFI"], ff["BSF2"]][cls]
        fn = rng.uniform(2800, 3800)           # frekuensi resonansi struktur
        zeta = rng.uniform(0.04, 0.07)
        Lh = int(0.004 * FS)
        th = np.arange(Lh) / FS
        h = np.exp(-zeta * 2 * np.pi * fn * th) * np.sin(2 * np.pi * fn * np.sqrt(1 - zeta ** 2) * th)
        Tf = 1 / f0
        nk = int(T * f0) + 1
        tk = np.arange(nk) * Tf + rng.normal(0, 0.01 * Tf, nk) + rng.uniform(0, Tf)
        if cls == 1:
            q = np.ones(nk)
        elif cls == 2:
            q = 0.6 + 0.4 * np.cos(2 * np.pi * fr * tk)
        else:
            q = 0.6 + 0.4 * np.cos(2 * np.pi * ff["FTF"] * tk)
        amp = A0 * sev * q * (1 + 0.1 * rng.standard_normal(nk))
        imp = np.zeros(N + Lh)
        for k in range(nk):
            i0 = int(round(tk[k] * FS))
            if 0 <= i0 < N:
                imp[i0:i0 + Lh] += amp[k] * h
        x += imp[:N]
    return x


# ---------------- 2. Ekstraksi fitur ----------------
def envelope_spectrum(x):
    X = np.fft.fft(x)
    f = np.fft.fftfreq(N, 1 / FS)
    m = (np.abs(f) >= BAND[0]) & (np.abs(f) <= BAND[1])
    Xb = X * m
    H = np.zeros(N); H[0] = 1; H[1:N // 2] = 2; H[N // 2] = 1   # sinyal analitik
    env = np.abs(np.fft.ifft(Xb * H))
    env = env - env.mean()
    E = np.abs(np.fft.fft(env)) / N * 2
    fe = np.arange(N) / N * FS
    return fe[:N // 2], E[:N // 2], env


def env_indicator(fe, E, f0):
    base = np.median(E[(fe >= 5) & (fe <= 600)]) + 1e-12
    s = 0
    for hmn in (1, 2):
        w = (fe >= hmn * f0 - 3) & (fe <= hmn * f0 + 3)
        s += E[w].max()
    return s / base


def features(x, rpm):
    rms = np.sqrt(np.mean(x ** 2))
    pk = np.max(np.abs(x))
    mabs = np.mean(np.abs(x))
    xc = x - x.mean()
    sd = np.sqrt(np.mean(xc ** 2))
    kurt = np.mean(xc ** 4) / sd ** 4
    skew = np.mean(xc ** 3) / sd ** 3
    fe, E, _ = envelope_spectrum(x)
    _, ff = fault_freqs(rpm)
    eo, ei, eb = (env_indicator(fe, E, ff[k]) for k in ("BPFO", "BPFI", "BSF2"))
    return np.array([rms, pk, pk / rms, kurt, skew, rms / mabs, pk / mabs, eo, ei, eb])


FEAT_NAMES = ["RMS", "Peak", "CrestFactor", "Kurtosis", "Skewness", "ShapeFactor",
              "ImpulseFactor", "EnvBPFO", "EnvBPFI", "EnvBSF"]

# ---------------- Dataset ----------------
NPC = 300
X, y, sev, rpmv = [], [], [], []
for c in range(4):
    for i in range(NPC):
        s = 0.0 if c == 0 else rng.uniform(0.05, 1.0)
        rpm = RPMS[rng.integers(4)] + rng.uniform(-5, 5)
        noise = rng.uniform(0.04, 0.10)
        xs = simulate(c, s, rpm, noise, rng)
        X.append(features(xs, rpm)); y.append(c); sev.append(s); rpmv.append(rpm)
X, y, sev = np.array(X), np.array(y), np.array(sev)
np.savez(os.path.join(OUT, "dataset.npz"), X=X, y=y, sev=sev)

idx = rng.permutation(len(y))
ntr, nva = int(0.70 * len(y)), int(0.15 * len(y))
itr, iva, ite = idx[:ntr], idx[ntr:ntr + nva], idx[ntr + nva:]

# ---------------- 3. JST ----------------
sc = MinMaxScaler((-1, 1)).fit(X[itr])
mlp = MLPClassifier(hidden_layer_sizes=(12,), activation="tanh", solver="lbfgs",
                    max_iter=2000, alpha=1e-3, random_state=1)
mlp.fit(sc.transform(np.vstack([X[itr]])), y[itr])
P = mlp.predict_proba(sc.transform(X))
yhat = P.argmax(1)
acc = {k: accuracy_score(y[i], yhat[i]) for k, i in (("train", itr), ("val", iva), ("test", ite))}
cm = confusion_matrix(y[ite], yhat[ite], labels=range(4))
cm_all = confusion_matrix(y, yhat, labels=range(4))
print("JST akurasi:", acc)
print(cm)
print(classification_report(y[ite], yhat[ite], target_names=CLASSES, digits=3))


# ---------------- 4. FIS Mamdani ----------------
def trimf(x, a, b, c):
    x = np.asarray(x, float)
    y1 = np.where(b > a, (x - a) / (b - a + 1e-12), (x >= a).astype(float))
    y2 = np.where(c > b, (c - x) / (c - b + 1e-12), (x <= c).astype(float))
    return np.clip(np.minimum(y1, y2), 0, 1)


def trapmf(x, a, b, c, d):
    x = np.asarray(x, float)
    y1 = np.ones_like(x) if b == a else (x - a) / (b - a)
    y2 = np.ones_like(x) if d == c else (d - x) / (d - c)
    return np.clip(np.minimum(np.minimum(y1, 1), y2), 0, 1)


# Fungsi keanggotaan (parameter IDENTIK dengan build_mamdani_fis.m)
MF_IN = {
    "DFI":      {"range": [0, 150], "L": [0, 0, 6, 15],         "M": [8, 35, 70],        "H": [45, 90, 150, 150]},
    "RMS":      {"range": [0, 0.4], "L": [0, 0, 0.09, 0.11],    "M": [0.09, 0.13, 0.18], "H": [0.14, 0.2, 0.4, 0.4]},
    "Kurtosis": {"range": [0, 30],  "L": [0, 0, 3.3, 4.5],      "M": [3.5, 7, 11],       "H": [9, 14, 30, 30]},
}
MF_OUT = {"Normal": ("trim", [0, 0, 20]), "Ringan": ("trim", [5, 25, 45]),
          "Sedang": ("trim", [30, 50, 70]), "Berat": ("trim", [55, 75, 95]),
          "Kritis": ("trim", [80, 100, 100])}
OUTN = list(MF_OUT)
# Tabel aturan: RULE[dfi][rms][kurt] (0=L,1=M,2=H) -> indeks output
N_, R_, S_, B_, K_ = range(5)
RULE = [[[N_, N_, R_], [N_, R_, R_], [R_, S_, S_]],
        [[R_, R_, S_], [R_, S_, S_], [S_, B_, B_]],
        [[S_, S_, B_], [S_, S_, B_], [B_, K_, K_]]]


def mf_in(name, v):
    p = MF_IN[name]
    v = np.clip(v, p["range"][0], p["range"][1])
    return np.array([trapmf(v, *p["L"]), trimf(v, *p["M"]), trapmf(v, *p["H"])])


ZU = np.linspace(0, 100, 101)   # = NumSamplePoints default MATLAB
MU_OUT = np.array([trimf(ZU, *MF_OUT[k][1]) for k in OUTN])


def mamdani(dfi, rms, kurt):
    a, b, c = mf_in("DFI", dfi), mf_in("RMS", rms), mf_in("Kurtosis", kurt)
    agg = np.zeros_like(ZU)
    for i in range(3):
        for j in range(3):
            for k in range(3):
                w = min(a[i], b[j], c[k])           # AND = min
                if w > 0:
                    agg = np.maximum(agg, np.minimum(w, MU_OUT[RULE[i][j][k]]))  # implikasi min, agregasi max
    return 0.0 if agg.sum() == 0 else float((agg * ZU).sum() / agg.sum())   # centroid


def fis_inputs(F):
    return np.max(F[:, 7:10], axis=1), F[:, 0], F[:, 3]


dfi, rmsv, kur = fis_inputs(X)
SI = np.array([mamdani(a, b, c) for a, b, c in zip(dfi, rmsv, kur)])
r_m = np.corrcoef(SI, sev * 100)[0, 1]
print("Mamdani: korelasi Pearson SI vs severity sebenarnya =", round(r_m, 3))


def sev_cat(v):  # 0-100 -> kategori
    return np.digitize(v, [20, 40, 60, 80])


CATS = ["Normal", "Ringan", "Sedang", "Berat", "Kritis"]
cat_true = sev_cat(sev * 100)
cat_m = sev_cat(SI)
acc_cat_m = np.mean(cat_true == cat_m); acc_cat_m1 = np.mean(np.abs(cat_true - cat_m) <= 1)
print("Mamdani: akurasi kategori =", round(acc_cat_m, 3), " (+-1 kategori:", round(acc_cat_m1, 3), ")")


# ---------------- 5. ANFIS (Sugeno orde-1, 3 input x 3 gbellmf = 27 aturan) ----------------
def anfis_inputs(F):
    return np.column_stack([np.log10(np.max(F[:, 7:10], 1)), np.log10(F[:, 0]), np.log10(F[:, 3])])


Z = anfis_inputs(X)
tgt = sev * 100


class ANFIS:
    def __init__(self, Xtr, nmf=3):
        self.nin = Xtr.shape[1]; self.nmf = nmf
        lo, hi = Xtr.min(0), Xtr.max(0)
        self.c = np.array([np.linspace(lo[i], hi[i], nmf) for i in range(self.nin)])
        self.a = np.array([[(hi[i] - lo[i]) / (2 * (nmf - 1))] * nmf for i in range(self.nin)])
        self.b = 2.0 * np.ones((self.nin, nmf))
        self.idx = np.array(np.meshgrid(*[range(nmf)] * self.nin, indexing="ij")).reshape(self.nin, -1).T
        self.nr = self.idx.shape[0]

    def mu(self, X):
        d = (X[:, :, None] - self.c[None]) / self.a[None]
        return 1 / (1 + np.abs(d) ** (2 * self.b[None])), d

    def firing(self, X):
        m, d = self.mu(X)
        W = np.ones((X.shape[0], self.nr))
        for i in range(self.nin):
            W *= m[:, i, self.idx[:, i]]
        return W, m, d

    def design(self, X, Wn):
        Xa = np.hstack([X, np.ones((X.shape[0], 1))])
        return (Wn[:, :, None] * Xa[:, None, :]).reshape(X.shape[0], -1), Xa

    def predict(self, X):
        W, _, _ = self.firing(X)
        Wn = W / (W.sum(1, keepdims=True) + 1e-12)
        A, _ = self.design(X, Wn)
        return A @ self.theta

    def fit(self, X, y, Xv, yv, epochs=60, lr=0.01):
        hist = []
        best = (np.inf, None)
        for ep in range(epochs):
            W, m, d = self.firing(X)
            S = W.sum(1, keepdims=True) + 1e-12
            Wn = W / S
            A, Xa = self.design(X, Wn)
            self.theta = np.linalg.lstsq(A, y, rcond=None)[0]         # forward pass: LSE
            fr = (Xa @ self.theta.reshape(self.nr, -1).T)               # keluaran tiap aturan
            yh = (Wn * fr).sum(1)
            e = yh - y
            dW = e[:, None] * (fr - yh[:, None]) / S                    # dE/dW_r
            # backward pass: gradien premis
            for i in range(self.nin):
                for j in range(self.nmf):
                    rules = self.idx[:, i] == j
                    mij = m[:, i, j] + 1e-12
                    dmu_dc, dmu_da = self._dmu(d[:, i, j], i, j)
                    g = (dW[:, rules] * W[:, rules]).sum(1) / mij
                    self.c[i, j] -= lr * np.mean(g * dmu_dc)
                    self.a[i, j] -= lr * np.mean(g * dmu_da)
            self.a = np.maximum(self.a, 1e-3)
            rtr = np.sqrt(np.mean(e ** 2)); rva = np.sqrt(np.mean((self.predict(Xv) - yv) ** 2))
            hist.append((rtr, rva))
            if rva < best[0]:
                best = (rva, (self.c.copy(), self.a.copy(), self.b.copy(), self.theta.copy()))
        self.c, self.a, self.b, self.theta = best[1]
        return np.array(hist)

    def _dmu(self, dd, i, j):
        b, a = self.b[i, j], self.a[i, j]
        u = np.abs(dd) ** (2 * b)
        m = 1 / (1 + u)
        common = -m ** 2 * 2 * b * np.abs(dd) ** (2 * b - 1) * np.sign(dd)
        return common * (-1 / a), common * (-dd / a)


an = ANFIS(Z[itr])
hist = an.fit(Z[itr], tgt[itr], Z[iva], tgt[iva], epochs=60, lr=0.05)
SA = np.clip(an.predict(Z), 0, 100)
rmse_a = {k: float(np.sqrt(np.mean((SA[i] - tgt[i]) ** 2))) for k, i in (("train", itr), ("val", iva), ("test", ite))}
rmse_m = float(np.sqrt(np.mean((SI[ite] - tgt[ite]) ** 2)))
r_a = np.corrcoef(SA[ite], tgt[ite])[0, 1]
cat_a = sev_cat(SA)
acc_cat_a = np.mean(cat_true[ite] == cat_a[ite]); acc_cat_a1 = np.mean(np.abs(cat_true[ite] - cat_a[ite]) <= 1)
print("ANFIS RMSE:", rmse_a, " r(test) =", round(r_a, 3), " akurasi kategori(test) =", round(acc_cat_a, 3), acc_cat_a1)
print("Mamdani RMSE(test) =", round(rmse_m, 2), " r(test) =", round(np.corrcoef(SI[ite], tgt[ite])[0, 1], 3))

# ---------------- Fusi keparahan (rerata Mamdani & ANFIS) ----------------
SF = 0.5 * (SI + SA)
rmse_f = float(np.sqrt(np.mean((SF[ite] - tgt[ite]) ** 2)))
r_f = float(np.corrcoef(SF[ite], tgt[ite])[0, 1])
cat_f = sev_cat(SF)
acc_cat_f = float(np.mean(cat_true[ite] == cat_f[ite])); acc_cat_f1 = float(np.mean(np.abs(cat_true[ite] - cat_f[ite]) <= 1))
print("Fusi: RMSE(test) =", round(rmse_f, 2), " r =", round(r_f, 3), " akurasi kategori =", round(acc_cat_f, 3), acc_cat_f1)
# matriks kebingungan kategori (fusi, data uji)
cm_cat = confusion_matrix(cat_true[ite], cat_f[ite], labels=range(5))
print(cm_cat)

# ---------------- Simpan metrik ----------------
fault_mask = y > 0
res = dict(acc=acc, cm_test=cm.tolist(), cm_all=cm_all.tolist(), n_train=len(itr), n_val=len(iva), n_test=len(ite),
           report=classification_report(y[ite], yhat[ite], target_names=CLASSES, digits=3, output_dict=True),
           mamdani=dict(r_all=float(r_m), r_test=float(np.corrcoef(SI[ite], tgt[ite])[0, 1]), rmse_test=rmse_m,
                        acc_cat=float(acc_cat_m), acc_cat_pm1=float(acc_cat_m1),
                        acc_cat_test=float(np.mean(cat_true[ite] == cat_m[ite])),
                        acc_cat_pm1_test=float(np.mean(np.abs(cat_true[ite] - cat_m[ite]) <= 1))),
           anfis=dict(rmse=rmse_a, r_test=float(r_a), acc_cat_test=float(acc_cat_a), acc_cat_pm1_test=float(acc_cat_a1),
                      epochs=len(hist)),
           fusi=dict(rmse_test=rmse_f, r_test=r_f, acc_cat_test=acc_cat_f, acc_cat_pm1_test=acc_cat_f1, cm_cat=cm_cat.tolist()),
           mult=MULT, feat_mean={CLASSES[c]: X[y == c].mean(0).tolist() for c in range(4)},
           feat_std={CLASSES[c]: X[y == c].std(0).tolist() for c in range(4)})
json.dump(res, open(os.path.join(OUT, "metrics.json"), "w"), indent=1)

# ---------------- Grafik ----------------
plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": .3, "figure.dpi": 150})
COL = ["#2b6cb0", "#dd6b20", "#2f855a", "#9b2c2c"]

# G1: contoh sinyal waktu 4 kondisi
rr = np.random.default_rng(7)
fig, ax = plt.subplots(4, 1, figsize=(8, 7), sharex=True)
ex = {}
for c in range(4):
    xs = simulate(c, 0.0 if c == 0 else 0.6, 1797, 0.06, rr); ex[c] = xs
    t = np.arange(N) / FS
    ax[c].plot(t[:1800] * 1000, xs[:1800], lw=.6, color=COL[c])
    ax[c].set_ylabel("a (g)"); ax[c].set_title(f"{CLASSES[c]}" + ("" if c == 0 else " (severity 0,6)"), fontsize=9, loc="left")
ax[-1].set_xlabel("Waktu (ms)")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_sinyal_waktu.png")); plt.close(fig)

# G2: spektrum envelope 4 kondisi + penanda frekuensi kerusakan
_, ff = fault_freqs(1797)
fig, ax = plt.subplots(4, 1, figsize=(8, 7), sharex=True)
for c in range(4):
    fe, E, _ = envelope_spectrum(ex[c])
    m = fe <= 500
    ax[c].plot(fe[m], E[m], lw=.7, color=COL[c])
    for k, ls in (("BPFO", "--"), ("BPFI", ":"), ("BSF2", "-.")):
        ax[c].axvline(ff[k], color="k", ls=ls, lw=.7, alpha=.6)
    ax[c].set_title(CLASSES[c], fontsize=9, loc="left"); ax[c].set_ylabel("|E(f)|")
ax[0].text(ff["BPFO"] + 2, ax[0].get_ylim()[1] * .8, "BPFO", fontsize=7)
ax[0].text(ff["BPFI"] + 2, ax[0].get_ylim()[1] * .8, "BPFI", fontsize=7)
ax[0].text(ff["BSF2"] + 2, ax[0].get_ylim()[1] * .55, "2xBSF", fontsize=7)
ax[-1].set_xlabel("Frekuensi (Hz)")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_spektrum_envelope.png")); plt.close(fig)

# G3: confusion matrix (test)
fig, ax = plt.subplots(figsize=(5, 4.3))
im = ax.imshow(cm, cmap="Blues")
for i in range(4):
    for j in range(4):
        ax.text(j, i, cm[i, j], ha="center", va="center", color="white" if cm[i, j] > cm.max() / 2 else "black")
ax.set_xticks(range(4)); ax.set_yticks(range(4)); ax.set_xticklabels(CLASSES, rotation=20); ax.set_yticklabels(CLASSES)
ax.set_xlabel("Prediksi JST"); ax.set_ylabel("Kelas sebenarnya"); ax.grid(False)
ax.set_title(f"Confusion matrix data uji (akurasi {acc['test'] * 100:.1f}%)", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_confusion_matrix.png")); plt.close(fig)

# G4: sebaran fitur
fig, ax = plt.subplots(1, 2, figsize=(9, 3.8))
for c in range(4):
    m = y == c
    ax[0].scatter(X[m, 3], X[m, 0], s=6, alpha=.6, color=COL[c], label=CLASSES[c])
    ax[1].scatter(X[m, 7], X[m, 8], s=6, alpha=.6, color=COL[c], label=CLASSES[c])
ax[0].set_xlabel("Kurtosis"); ax[0].set_ylabel("RMS (g)"); ax[0].set_xscale("log")
ax[1].set_xlabel("Indikator envelope BPFO"); ax[1].set_ylabel("Indikator envelope BPFI")
ax[1].set_xscale("log"); ax[1].set_yscale("log"); ax[0].legend(fontsize=8, markerscale=2)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_sebaran_fitur.png")); plt.close(fig)

# G5: fungsi keanggotaan FIS
fig, ax = plt.subplots(2, 2, figsize=(9, 6))
for a_, nm, un in zip(ax.flat[:3], ["DFI", "RMS", "Kurtosis"], ["DFI (-)", "RMS (g)", "Kurtosis (-)"]):
    p = MF_IN[nm]; v = np.linspace(*p["range"], 500); mm = mf_in(nm, v)
    for k, lab in enumerate(["Rendah", "Sedang", "Tinggi"]):
        a_.plot(v, mm[k], lw=1.5, label=lab)
    a_.set_xlabel(un); a_.set_ylabel("μ"); a_.legend(fontsize=8)
for k, nm in enumerate(OUTN):
    ax[1, 1].plot(ZU, MU_OUT[k], lw=1.5, label=nm)
ax[1, 1].set_xlabel("Indeks Keparahan (0-100)"); ax[1, 1].legend(fontsize=7)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_fungsi_keanggotaan.png")); plt.close(fig)

# G6: severity estimasi vs sebenarnya
fig, ax = plt.subplots(1, 2, figsize=(9, 3.9), sharey=True)
for a_, est, nm, rr_ in ((ax[0], SI, "FIS Mamdani", np.corrcoef(SI[ite], tgt[ite])[0, 1]), (ax[1], SA, "ANFIS", r_a)):
    for c in range(4):
        m = (y == c)[ite]
        a_.scatter(tgt[ite][m], est[ite][m], s=10, alpha=.7, color=COL[c], label=CLASSES[c])
    a_.plot([0, 100], [0, 100], "k--", lw=.8)
    a_.set_title(f"{nm} (data uji, r = {rr_:.3f})", fontsize=10); a_.set_xlabel("Severity sebenarnya ×100")
ax[0].set_ylabel("Indeks keparahan estimasi"); ax[0].legend(fontsize=7)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_severity_estimasi.png")); plt.close(fig)

# G7: kurva latih ANFIS
fig, ax = plt.subplots(figsize=(6, 3.5))
ax.plot(hist[:, 0], label="RMSE latih"); ax.plot(hist[:, 1], label="RMSE validasi")
ax.set_xlabel("Epoch"); ax.set_ylabel("RMSE"); ax.legend(); ax.set_title("Kurva pelatihan ANFIS (hybrid learning)", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_anfis_training.png")); plt.close(fig)

# G8: permukaan kendali FIS (DFI vs RMS, Kurtosis = 6)
g1 = np.linspace(0, 150, 41); g2 = np.linspace(0, 0.4, 41)
Zs = np.array([[mamdani(a, b, 6.0) for a in g1] for b in g2])
fig = plt.figure(figsize=(6, 4.5)); axx = fig.add_subplot(111, projection="3d")
G1, G2 = np.meshgrid(g1, g2)
axx.plot_surface(G1, G2, Zs, cmap="viridis", edgecolor="none")
axx.set_xlabel("DFI"); axx.set_ylabel("RMS (g)"); axx.set_zlabel("Indeks keparahan")
axx.set_title("Permukaan FIS (Kurtosis = 6)", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_permukaan_fis.png")); plt.close(fig)

# G9: data konteks
fig, ax = plt.subplots(1, 2, figsize=(9, 3.6))
yrs = [2020, 2021, 2022, 2023, 2024]; ind = [89133, 100313, 113565, 115341, 118778]
ax[0].bar([str(v) for v in yrs], [v / 1000 for v in ind], color="#2b6cb0")
for i, v in enumerate(ind): ax[0].text(i, v / 1000 + 1.5, f"{v / 1000:.1f}", ha="center", fontsize=8)
ax[0].set_ylabel("TWh"); ax[0].set_title("Konsumsi listrik sektor industri Indonesia\n(HEESI 2024, KESDM)", fontsize=9)
ax[0].set_ylim(0, 135)
lab = ["Bearing", "Stator", "Rotor", "Lainnya"]
ieee = [42, 28, 8, 22]; epri = [41, 36, 9, 14]
xx = np.arange(4); w = .38
ax[1].bar(xx - w / 2, ieee, w, label="IEEE", color="#2b6cb0"); ax[1].bar(xx + w / 2, epri, w, label="EPRI", color="#dd6b20")
ax[1].set_xticks(xx); ax[1].set_xticklabels(lab); ax[1].set_ylabel("% kegagalan")
ax[1].set_title("Distribusi kegagalan motor induksi\n(dirangkum Hamani dkk., 2025)", fontsize=9); ax[1].legend(fontsize=8)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_data_konteks.png")); plt.close(fig)

# G10: contoh keluaran diagnosis terintegrasi (dashboard satu sampel)
REKOM = ["Operasi normal - monitoring rutin bulanan", "Kerusakan awal - monitoring mingguan, cek pelumasan",
         "Jadwalkan penggantian pada shutdown terencana", "Ganti bearing <= 2 minggu, kurangi beban",
         "KRITIS - hentikan mesin terkendali & ganti bearing"]
rr = np.random.default_rng(11)
xs = simulate(2, 0.65, 1772, 0.07, rr)
F1 = features(xs, 1772)[None]
p1 = mlp.predict_proba(sc.transform(F1))[0]
d1, r1, k1 = fis_inputs(F1)
si1 = mamdani(d1[0], r1[0], k1[0]); sa1 = float(np.clip(an.predict(anfis_inputs(F1))[0], 0, 100)); sf1 = (si1 + sa1) / 2
fig = plt.figure(figsize=(10, 6.2))
gs = fig.add_gridspec(2, 2)
a1 = fig.add_subplot(gs[0, 0]); t = np.arange(N) / FS
a1.plot(t[:2400] * 1000, xs[:2400], lw=.5, color=COL[2]); a1.set_xlabel("Waktu (ms)"); a1.set_ylabel("a (g)")
a1.set_title("Sinyal vibrasi masukan (1772 rpm)", fontsize=10)
a2 = fig.add_subplot(gs[0, 1]); fe, E, _ = envelope_spectrum(xs); m = fe <= 500
_, ffx = fault_freqs(1772)
a2.plot(fe[m], E[m], lw=.7, color="k")
for k, cc in (("BPFO", COL[1]), ("BPFI", COL[2]), ("BSF2", COL[3])):
    a2.axvline(ffx[k], color=cc, ls="--", lw=1, label=k.replace("BSF2", "2xBSF"))
a2.legend(fontsize=7); a2.set_xlabel("Frekuensi (Hz)"); a2.set_title("Spektrum envelope (2-5 kHz)", fontsize=10)
a3 = fig.add_subplot(gs[1, 0])
bars = a3.bar(CLASSES, p1 * 100, color=COL)
for b_, v in zip(bars, p1): a3.text(b_.get_x() + b_.get_width() / 2, v * 100 + 2, f"{v * 100:.1f}%", ha="center", fontsize=8)
a3.set_ylim(0, 110); a3.set_ylabel("Probabilitas (%)"); a3.set_title("Keluaran JST: jenis kerusakan", fontsize=10)
a4 = fig.add_subplot(gs[1, 1])
zc = ["#38a169", "#d69e2e", "#dd6b20", "#e53e3e", "#742a2a"]
for i, (lo, hi) in enumerate([(0, 20), (20, 40), (40, 60), (60, 80), (80, 100)]):
    a4.axvspan(lo, hi, color=zc[i], alpha=.18); a4.text((lo + hi) / 2, 3.35, CATS[i], ha="center", fontsize=8)
for j, (nm, v) in enumerate((("Mamdani", si1), ("ANFIS", sa1), ("Fusi", sf1))):
    a4.barh(2 - j, v, color="#2d3748", height=.5); a4.text(v + 1, 2 - j, f"{v:.1f}", va="center", fontsize=9)
a4.set_yticks([2, 1, 0]); a4.set_yticklabels(["FIS Mamdani", "ANFIS", "Fusi"]); a4.set_xlim(0, 100); a4.set_ylim(-.5, 3.6)
a4.set_xlabel("Indeks keparahan (0-100)"); a4.set_title("Keluaran fuzzy: tingkat keparahan", fontsize=10)
c1 = int(sev_cat(np.array([sf1]))[0])
fig.suptitle(f"[Severity simulasi 0,65]  Diagnosis: {CLASSES[p1.argmax()]} | Keparahan {CATS[c1]} ({sf1:.0f}/100) | Rekomendasi: {REKOM[c1]}",
             fontsize=10, fontweight="bold")
fig.tight_layout(); fig.savefig(os.path.join(OUT, "fig_contoh_diagnosis.png")); plt.close(fig)
json.dump(dict(p=p1.tolist(), si=si1, sa=sa1, sf=sf1, cat=CATS[c1], dfi=float(d1[0]), rms=float(r1[0]), kurt=float(k1[0])),
          open(os.path.join(OUT, "contoh_diagnosis.json"), "w"), indent=1)
print("Selesai. Grafik di", OUT)
