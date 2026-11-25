"""同世代くらべ: 記事生成に渡す『正しい数字』とトピック定義"""
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "engine"))
from stats_core import income_percentile, savings_percentile
from math import exp, log
man = lambda v: f"{v:,.0f}万円"

SEASONAL = {
    1: [("冬のボーナス後、同世代の貯金はいくら増えた? 20代・30代の中央値", "savings", "savings")],
    3: [("新年度の昇給で同い年の平均年収はどう動く? 年齢別の年収カーブ", "age", "income")],
    4: [("新卒の初任給は同世代の中でどの位置? 学歴別初任給と22歳の年収分布", "tenshoku", "up")],
    6: [("夏のボーナス込みで年収いくらなら同世代の上位30%?", "age", "income")],
    9: [("国税庁の最新『民間給与実態統計』で変わった年齢別平均年収(速報)", "age", "income")],
    10: [("転職市場が動く秋: 20代後半で転職して年収が上がった人の割合", "tenshoku", "up")],
    12: [("今年の貯金額は同世代の上位何%? 年末に確認したい中央値", "savings", "savings")],
}
EVERGREEN = [
    ("28歳の平均年収はいくら? 男女別の中央値と『上位30%』のライン", "age", "income"),
    ("30歳で年収400万円は低い? 同い年の分布で見る位置", "age", "income"),
    ("25歳の年収中央値と、300万円台が多数派である理由", "age", "income"),
    ("年収500万円は何歳で平均を超える? 男女別の年齢カーブ", "age", "income"),
    ("30歳で貯金100万円は少ない? 30代の中央値と貯金ゼロの割合", "savings", "savings"),
    ("20代の貯金中央値が37万円という現実と、平均255万円との差の正体", "savings", "savings"),
    ("転職で年収が上がる人は何割? 20代と30代前半の差", "tenshoku", "up"),
    ("大企業に転職すると月給の中央値はいくら変わる? 企業規模別の分位数", "tenshoku", "up"),
    ("係長・課長になると月給はいくら? 役職別の給与と平均年齢", "tenshoku", "up"),
    ("女性の年収は30代で頭打ちになる? 年齢別の男女差を統計で見る", "age", "income"),
    ("20代後半の年収が高い都道府県ランキングと、東京との差の正体", "pref", "income"),
    ("地方から東京に転職すると20代の年収はいくら上がる? 都道府県別の差", "pref", "income"),
    ("同じ県内でも大企業と中小で20代の年収はいくら違う? 都道府県別の企業規模差", "pref", "income"),
    ("20代後半で年収が高い職種ランキング上位20と、その共通点", "job", "income"),
    ("ITエンジニア(ソフトウェア作成者)の年齢別年収と、30代でどこまで伸びるか", "job", "income"),
    ("看護師・保育士・介護職の20代の年収を全職種平均と比べる", "job", "income"),
]

def example_table(datasets, category):
    S, M = datasets["stats"], datasets["model"]
    rows = []
    if category == "age":
        rows.append("| 年齢 | 男女計 平均 | 男性 平均 | 女性 平均 | 男性 中央値(推計) | 女性 中央値(推計) |\n|---|---|---|---|---|---|")
        for a in (22, 24, 25, 26, 28, 30, 32, 35, 39):
            mm, mf = M["income"]["male"]["mean_by_age"][str(a)], M["income"]["female"]["mean_by_age"][str(a)]
            medm = exp(log(mm) - M["income"]["male"]["sigma_age"] ** 2 / 2); medf = exp(log(mf) - M["income"]["female"]["sigma_age"] ** 2 / 2)
            rows.append(f"| {a}歳 | {man(M['income']['all']['mean_by_age'][str(a)])} | {man(mm)} | {man(mf)} | {man(medm)} | {man(medf)} |")
        rows.append("\n| 年齢×性別 | 年収300万円 | 400万円 | 500万円 | 600万円 | 800万円 |\n|---|---|---|---|---|---|")
        for a, g in ((25, "male"), (25, "female"), (28, "male"), (28, "female"), (30, "male"), (30, "female"), (35, "male"), (35, "female")):
            rows.append(f"| {a}歳{'男性' if g=='male' else '女性'} | " + " | ".join(f"上位{max(1,(1-income_percentile(M, g, a, inc)[0])*100):.0f}%" for inc in (300, 400, 500, 600, 800)) + " |")
        n = S["nta_age_avg"]; rows.append("\n国税庁 年齢階層別平均給与(令和6年分): " + ", ".join(f"{b} 男{n['male'][i]/10:.0f}万/女{n['female'][i]/10:.0f}万" for i, b in enumerate(n["brackets"]) if 1 <= i <= 8))
        rows.append("1歳刻みの平均は5歳階級の線形補間、中央値は対数正規分布による推計値である旨を必ず書く。")
    elif category == "savings":
        jf = S["jflec_assets"]
        rows.append("| 年代・世帯 | 平均(ゼロ含む) | 中央値(ゼロ含む) | 貯金ゼロ率 | 保有者の中央値 |\n|---|---|---|---|---|")
        for hh, lab in (("single", "単身"), ("couple", "二人以上")):
            for k, v in jf[hh].items():
                rows.append(f"| {k} {lab} | {man(v['mean_incl']) if v['mean_incl'] else '—'} | {man(v['median_incl']) if v['median_incl'] else '—'} | {str(v['none_rate'])+'%' if v['none_rate'] else '—'} | {man(v['median_holders']) if v['median_holders'] else '—'} |")
        rows.append("\n| 20代単身の貯金額 | 同世代の中の位置 |\n|---|---|")
        for s in (0, 30, 50, 100, 200, 300, 500, 1000):
            rows.append(f"| {man(s)} | 上位{max(1,(1-savings_percentile(M,'single_20s',s))*100):.0f}% |")
        rows.append("\n| 30代単身の貯金額 | 同世代の中の位置 |\n|---|---|")
        for s in (0, 50, 100, 300, 500, 1000):
            rows.append(f"| {man(s)} | 上位{max(1,(1-savings_percentile(M,'single_30s',s))*100):.0f}% |")
        rows.append("J-FLEC「家計の金融行動に関する世論調査(2025年)」。二次引用を含む旨と、金融資産の定義(預貯金の日常分を除く+株・投信・保険)を書く。")
    elif category == "tenshoku":
        jc = S["job_change_wage"]; rows.append("| 年齢 | 転職で賃金が増加 | うち1割以上増加 | 減少 |\n|---|---|---|---|")
        for r in jc["rows"]: rows.append(f"| {r['age']} | {r['up']}% | {r['up10']}% | {r['down']}% |")
        q = S["mhlw_quantiles"]; rows.append("\n| 企業規模 | 中央値(計) | 男性中央値 | 女性中央値 | 上位10%(計) |\n|---|---|---|---|---|")
        for sz in ("大企業", "中企業", "小企業", "計"): rows.append(f"| {sz} | {q['all'][sz]['median']}千円 | {q['male'][sz]['median']}千円 | {q['female'][sz]['median']}千円 | {q['all'][sz]['d9']}千円 |")
        rows.append("\n| 役職 | 月給(計) | 平均年齢 |\n|---|---|---|"); rows += [f"| {r['name']} | {r['all']}千円 | {r['age']}歳 |" for r in S["mhlw_position"]["rows"]]
        rows.append("\n| 学歴 | 初任給(計) |\n|---|---|"); rows += [f"| {r['name']} | {r['all']}千円 |" for r in S["mhlw_new_grad"]["rows"]]
        di = S["job_change_di"]; rows.append("\n賃金変動D.I.(2023年): " + ", ".join(f"{c} {v:+.1f}" for c, v in zip(di["cols"], di["rows"]["2023"])))
        rows.append("雇用動向調査は令和6年上半期の値である旨、月給は所定内給与(残業・賞与除く)である旨を書く。")
    if category in ("pref", "job"):
        return estat_table(datasets, category)
    return "\n".join(rows)

def _man(k): return f"{k/10:,.0f}万円"

def estat_table(datasets, category):
    P, J = datasets.get("estat_pref"), datasets.get("estat_job")
    rows = []
    if category == "pref" and P:
        nat = P["national"]
        for ai, lab in ((2, "25〜29歳"), (3, "30〜34歳")):
            ps = sorted(P["prefs"], key=lambda p: -p["data"]["all"]["ages"][ai]["計"]["annual"])
            rows.append(f"\n| {lab} 順位 | 都道府県 | 推計年収(男女計) | 男性 | 女性 | 1000人以上企業 | 10〜99人企業 |\n|---|---|---|---|---|---|---|")
            for i, p in enumerate(ps):
                if i < 10 or i >= 42:
                    d = p["data"]
                    rows.append(f"| {i+1} | {p['name']} | {_man(d['all']['ages'][ai]['計']['annual'])} | {_man(d['male']['ages'][ai]['計']['annual'])} | {_man(d['female']['ages'][ai]['計']['annual'])} | {_man(d['all']['ages'][ai]['1000人以上']['annual'])} | {_man(d['all']['ages'][ai]['10〜99人']['annual'])} |")
            rows.append(f"全国 {lab}: 男女計{_man(nat['all'][ai]['annual'])} 男性{_man(nat['male'][ai]['annual'])} 女性{_man(nat['female'][ai]['annual'])}")
        rows.append(f"出典: 厚労省 賃金構造基本統計調査({P['_meta']['year']}年)都道府県別第1表。推計年収=きまって支給額×12+年間賞与。一般労働者(短時間除く)である旨を書く。")
    if category == "job" and J and P:
        nat = P["national"]["all"]
        js = [j for j in J["jobs"] if j["name"] != "不詳" and (j["total"]["計"] or {}).get("workers10", 0) >= 300 and (j["ages"][2]["計"] or {}).get("workers10", 0) >= 30]
        js.sort(key=lambda j: -j["ages"][2]["計"]["annual"])
        rows.append("| 順位 | 職種 | 25〜29歳 | 30〜34歳 | 35〜39歳 |\n|---|---|---|---|---|")
        for i, j in enumerate(js):
            if i < 25 or i >= len(js) - 10 or any(k in j["name"] for k in ("ソフトウェア", "看護", "保育", "介護", "営業", "事務")):
                g = lambda ai: _man(j["ages"][ai]["計"]["annual"]) if j["ages"][ai] and (j["ages"][ai]["計"] or {}).get("workers10", 0) >= 30 else "標本少"
                rows.append(f"| {i+1} | {j['name']} | {g(2)} | {g(3)} | {g(4)} |")
        rows.append(f"全職種平均: 25〜29歳 {_man(nat[2]['annual'])} / 30〜34歳 {_man(nat[3]['annual'])}。全{len(js)}職種。男女計のみ。")
    return "\n".join(rows)

def context_note(datasets):
    return "国税庁 民間給与実態統計調査(令和6年分)、厚労省 賃金構造基本統計調査(令和7年)、雇用動向調査(令和6年上半期)、J-FLEC 家計の金融行動に関する世論調査(2025年)。中央値・分布は推計。"

def topics():
    return SEASONAL, EVERGREEN

def topic_for_source(name):
    if "都道府県" in name: return ("pref", "income")
    if "職種" in name: return ("job", "income")
    if "J-FLEC" in name: return ("savings", "savings")
    if "雇用動向" in name or "JILPT" in name: return ("tenshoku", "up")
    return ("age", "income")
