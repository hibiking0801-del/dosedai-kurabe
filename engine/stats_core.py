"""compare バーティカルの統計モデル。
- 国税庁 給与階級分布(性別)に対数正規分布を当てはめ σ を推定
- 年齢階層別平均給与を1歳刻みに補間し、年齢×性別の μ を決める
- 『同世代の上位何%』= Φ((ln x − μ)/σ)
- 貯蓄は『非保有(0)』+『保有者の対数正規』の混合モデル
model.json に書き出し、tools.js と pages.py が同じパラメータを使う。
"""
from __future__ import annotations
import json, math, sys
from pathlib import Path
import numpy as np
from math import erf, sqrt, log, exp

AGE_SIGMA_SHRINK = 0.9   # 年齢階層内の分散は全年齢混合より小さいと仮定(推計)
Phi = lambda z: 0.5 * (1 + erf(z / sqrt(2)))

def fit_lognormal(upper, counts):
    """階級上限と人数から、Φ^-1(F) = (ln x − μ)/σ の線形回帰で μ, σ を推定"""
    from statistics import NormalDist
    nd = NormalDist()
    c = np.array(counts, float); F = np.cumsum(c) / c.sum()
    xs, zs = [], []
    for u, f in zip(upper, F):
        if u >= 99999 or f >= 0.999 or f <= 0.001: continue
        xs.append(log(u)); zs.append(nd.inv_cdf(f))
    xs, zs = np.array(xs), np.array(zs)
    slope, intercept = np.polyfit(xs, zs, 1)      # z = slope·lnx + intercept → σ = 1/slope, μ = −intercept/slope
    sigma = 1 / slope; mu = -intercept / slope
    return mu, sigma

def age_mean(stats, gender, age):
    a = stats["nta_age_avg"]; mids = [lo + 2.5 for lo in a["bracket_lo"]]; mids[0] = 18; mids[-1] = 72
    vals = [v / 10 for v in a[gender]]   # 千円→万円
    if age <= mids[1]: return vals[1]    # 22〜24歳は20〜24階級の値(19歳以下との補間は学生が混ざるため使わない)
    return float(np.interp(age, mids[1:], vals[1:]))

def build_model(stats):
    m = {"_note": "stats_core.py が生成。年齢階層内σ=全体σ×%.2f の推計。貯蓄は非保有率+保有者の対数正規の混合" % AGE_SIGMA_SHRINK, "income": {}, "savings": {}}
    d = stats["nta_income_dist"]
    for g in ("male", "female", "all"):
        mu, sigma = fit_lognormal(d["upper"], d[g])
        m["income"][g] = {"mu_overall": mu, "sigma_overall": sigma, "sigma_age": sigma * AGE_SIGMA_SHRINK,
                          "mean_by_age": {str(age): round(age_mean(stats, g, age), 1) for age in range(20, 70)}}
    # 貯蓄: J-FLEC 2025 (二次引用)。保有者の中央値・平均から σ = sqrt(2·ln(mean/median))。欠損は2024年値で補完(要一次確認)
    jf = stats["jflec_assets"]
    from statistics import NormalDist
    def mix(none_rate, median_incl, med_h, mean_h, note):
        """σは保有者の平均/中央値比から、μは『ゼロ含む中央値』(見出しの値)に一致するよう較正"""
        sigma = sqrt(max(0.05, 2 * log(mean_h / med_h))); nr = none_rate / 100
        z = NormalDist().inv_cdf((0.5 - nr) / (1 - nr)); mu = log(median_incl) - z * sigma
        return {"none_rate": nr, "median_incl": median_incl, "median_holders": round(exp(mu)), "sigma": sigma, "mu": mu, "note": note}
    m["savings"]["single_20s"] = mix(jf["single"]["20代"]["none_rate"], jf["single"]["20代"]["median_incl"], jf["single"]["20代"]["median_holders"], jf["single"]["20代"]["mean_holders"], "J-FLEC2025 20代単身(二次引用)。分布はゼロ含む中央値に較正")
    m["savings"]["single_30s"] = mix(jf["single"]["30代"]["none_rate"], jf["single"]["30代"]["median_incl"], 305, 700, "非保有率・中央値はJ-FLEC2025、分散は2024年調査の保有者平均/中央値比から推定")
    m["savings"]["couple_20s"] = mix(30.0, 120, 150, 400, "20代二人以上は公表抜粋が未取得のため暫定値(要一次確認)")
    m["savings"]["couple_30s"] = mix(24.5, jf["couple"]["30代"]["median_incl"], 360, 909, "中央値はJ-FLEC2025、非保有率と分散は2024年調査から推定")
    return m

def income_percentile(model, gender, age, income_man):
    p = model["income"][gender]; mean = p["mean_by_age"][str(age)]; s = p["sigma_age"]
    mu = log(mean) - s * s / 2
    return Phi((log(income_man) - mu) / s), mean, exp(mu)   # (累積割合, 平均, 中央値)

def savings_percentile(model, key, amount_man):
    p = model["savings"][key]
    if amount_man <= 0: return p["none_rate"] / 2
    return p["none_rate"] + (1 - p["none_rate"]) * Phi((log(amount_man) - p["mu"]) / p["sigma"])

def add_estat_factors(model, vd):
    """e-Stat の都道府県×年齢×性、職種×年齢 から『全国比』の補正係数を作る(年齢階級インデックス0..11)"""
    pp, jp = vd / "estat_pref.json", vd / "estat_job.json"
    if not pp.exists(): return
    P = json.loads(pp.read_text(encoding="utf-8")); nat = P["national"]
    model["pref_factor"] = {"_note": "推計年収(きまって×12+賞与)の全国比。賃金構造基本統計調査 %s年" % P["_meta"]["year"], "prefs": []}
    for p in P["prefs"]:
        f = {g: [round(p["data"][g]["ages"][i]["計"]["annual"] / nat[g][i]["annual"], 3) if p["data"][g]["ages"][i] and nat[g][i] else 1.0 for i in range(12)] for g in ("all", "male", "female")}
        model["pref_factor"]["prefs"].append({"slug": p["slug"], "name": p["name"], "f": f})
    if jp.exists():
        J = json.loads(jp.read_text(encoding="utf-8")); model["job_factor"] = {"_note": "職種(小分類)の全国比。男女計", "jobs": []}
        for j in J["jobs"]:
            if j["name"] == "不詳" or (j["total"]["計"] or {}).get("workers10", 0) < 300: continue
            f = []
            for i in range(12):
                r = j["ages"][i] and j["ages"][i]["計"]
                f.append(round(r["annual"] / nat["all"][i]["annual"], 3) if r and (r.get("workers10") or 0) >= 30 and nat["all"][i] else None)
            ot = [(j["ages"][i]["計"] or {}).get("overtime") if j["ages"][i] and (j["ages"][i]["計"] or {}).get("workers10", 0) >= 30 else None for i in range(12)]
            model["job_factor"]["jobs"].append({"slug": j["slug"], "name": j["name"], "group": j.get("group", "その他"), "f": f, "ot": ot})
        model["job_factor"]["groups"] = list(dict.fromkeys(j["group"] for j in model["job_factor"]["jobs"]))
    # 都道府県を地方でまとめる(選択肢のグループ用)
    model["pref_factor"]["regions"] = list(dict.fromkeys(p["region"] for p in P["prefs"]))
    for row, p in zip(model["pref_factor"]["prefs"], P["prefs"]): row["region"] = p["region"]
    # 賞与は何か月分か(年齢×性別の全国平均)。月収入力の年収換算に使う
    model["bonus_months"] = {g: [round(nat[g][i]["bonus"] / nat[g][i]["kimatte"], 2) if nat[g][i] else 0 for i in range(12)] for g in ("all", "male", "female")}
    ip = vd / "estat_ind.json"
    if ip.exists():
        I = json.loads(ip.read_text(encoding="utf-8"))
        def series(rec_list, key):
            return [(r or {}).get(key) if r and (r.get("workers10") or 0) >= 30 else None for r in rec_list]
        inds = []
        for x in I["industries"]:
            d = x["data"]
            inds.append({"slug": x["slug"], "name": x["name"],
                         "ot": {g: series(d[g]["学歴計"]["ages"], "overtime") for g in ("all", "male", "female")},
                         "hours": {g: series(d[g]["学歴計"]["ages"], "hours") for g in ("all", "male", "female")},
                         "kimatte": {g: series(d[g]["学歴計"]["ages"], "kimatte") for g in ("all", "male", "female")}})
        model["overtime"] = {"_note": "超過実労働時間数(6月分・月)。賃金構造基本統計調査 %s年 産業別第1表。分布は公表されないため平均との比較のみ" % I["_meta"]["year"],
                             "industries": inds}

if __name__ == "__main__":
    vd = Path(__file__).resolve().parent.parent / "verticals" / "compare" / "data"
    stats = json.loads((vd / "stats.json").read_text(encoding="utf-8"))
    model = build_model(stats)
    add_estat_factors(model, vd)
    (vd / "model.json").write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")
    for g in ("male", "female", "all"):
        print(g, "σ_overall=%.3f" % model["income"][g]["sigma_overall"], "mean28=%.0f万" % model["income"][g]["mean_by_age"]["28"])
    for inc in (300, 400, 500, 600):
        p, mean, med = income_percentile(model, "male", 28, inc); print(f"28歳男性 {inc}万 → 上位{(1-p)*100:.0f}% (平均{mean:.0f} 中央値{med:.0f})")
    for s in (0, 50, 100, 300): print(f"20代単身 貯金{s}万 → 上位{(1-savings_percentile(model,'single_20s',s))*100:.0f}%")
