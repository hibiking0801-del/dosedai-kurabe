"""同世代くらべ: データから自動生成するページ群
- /age/{22..39}/            年齢ハブ(年収平均・中央値・分布・診断ツール埋め込み)
- /age/{age}/{male|female}/ 男女別
- /savings/{20s|30s}/        貯金
- /tenshoku/{scale|gakureki|yakushoku|di}/ 転職関連
"""
from __future__ import annotations
import sys, os, json, html
from math import exp, log
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "engine"))
from stats_core import income_percentile, Phi

AGES = list(range(22, 40))
G = {"all": "男女計", "male": "男性", "female": "女性"}
SRC = lambda stats, *names: [{"name": n, "url": stats["_meta"]["sources"][n]} for n in names]
NTA = "国税庁 民間給与実態統計調査(令和6年分) 第11表 年齢階層別平均給与"
NTA3 = "国税庁 民間給与実態統計調査(令和6年分) 第3表 給与階級別"
MHLW = "厚生労働省 令和7年賃金構造基本統計調査 結果の概況"
KOYO = "厚生労働省 雇用動向調査 転職入職者の賃金変動状況"
JF = "J-FLEC 家計の金融行動に関する世論調査(2025年)"
JIL = "JILPT ユースフル労働統計 転職による賃金変動D.I."
man = lambda v: f"{v:,.0f}万円"

def bracket_of(age):
    return "20〜24歳" if age < 25 else "25〜29歳" if age < 30 else "30〜34歳" if age < 35 else "35〜39歳"

def pct_table(model, gender, age):
    rows = ""
    for inc in (250, 300, 350, 400, 450, 500, 600, 700, 800, 1000):
        p, _, _ = income_percentile(model, gender, age, inc)
        rows += f"<tr><td>{man(inc)}</td><td>上位 {max(1,(1-p)*100):.0f}%</td><td>{'平均以上' if inc >= model['income'][gender]['mean_by_age'][str(age)] else '平均未満'}</td></tr>"
    return f"<table><thead><tr><th>年収</th><th>{age}歳{G[gender]}の中での位置</th><th>平均との比較</th></tr></thead><tbody>{rows}</tbody></table>"

def dist_bars(model, gender, age):
    """年収帯ごとの割合(推計)を横棒で"""
    p = model["income"][gender]; mean = p["mean_by_age"][str(age)]; s = p["sigma_age"]; mu = log(mean) - s * s / 2
    edges = [0, 200, 300, 400, 500, 600, 800, 1000, 99999]; out = ""
    for lo, hi in zip(edges[:-1], edges[1:]):
        f = (Phi((log(hi) - mu) / s) if hi < 99999 else 1) - (Phi((log(lo) - mu) / s) if lo > 0 else 0)
        label = f"{lo}〜{hi}万円" if hi < 99999 else f"{lo}万円以上"
        out += f'<div class="bar"><span style="width:110px">{label}</span><i style="width:{f*300:.0f}px"></i><span>{f*100:.0f}%</span></div>'
    return out

def age_page(cfg, stats, model, age, gender):
    mean = model["income"][gender]["mean_by_age"][str(age)]; s = model["income"][gender]["sigma_age"]; med = exp(log(mean) - s * s / 2)
    br = bracket_of(age); i = stats["nta_age_avg"]["brackets"].index(br)
    nta_m, nta_f, nta_a = (stats["nta_age_avg"][g][i] / 10 for g in ("male", "female", "all"))
    mh = stats["mhlw_age_wage"]; j = mh["brackets"].index(br); monthly = mh[gender][j]
    jc = next((r for r in stats["job_change_wage"]["rows"] if r["age"] == br), None)
    gl = G[gender]; title = f"{age}歳{'' if gender=='all' else gl}の平均年収・中央値はいくら? 同い年の中で上位何%かを診断"
    lead = (f"{age}歳{gl}の平均年収は <b>{man(mean)}</b>、中央値はおよそ <b>{man(med)}</b>(推計)。"
            f"国税庁の{br}の平均は男性{man(nta_m)}・女性{man(nta_f)}で、同じ年齢でも男女で{man(abs(nta_m-nta_f))}の差があります。"
            f"下の診断に自分の年収を入れると、{age}歳{gl}の中で上位何%かが分かります。")
    sections = [
        {"h2": f"{age}歳{gl}の年収分布(推計)", "html": dist_bars(model, gender, age) + f"<p class='muted'>国税庁の{br}の平均給与({man(nta_a)})と給与階級別分布から、対数正規分布で推計。1歳刻みの平均は5歳階級の補間値です。</p>"},
        {"h2": f"年収別: {age}歳{gl}の中での位置", "html": pct_table(model, gender, age)},
        {"h2": "月給ベース(残業・賞与を除く所定内給与)", "html": f"<p>厚生労働省「賃金構造基本統計調査(令和7年)」では、{br}{gl}の所定内給与は月額 <b>{monthly:.1f}千円</b>(約{monthly/10:.1f}万円)。全年齢平均は{mh['overall'][gender]:.1f}千円です。賞与を含めた年収換算では、所定内給与×12に賞与分(1〜4か月分)が上乗せされます。</p>"},
    ]
    if jc:
        sections.append({"h2": f"{br}で転職した人の年収はどうなった?", "html": f"<p>厚労省「雇用動向調査」(令和6年上半期)では、{br}の転職入職者のうち <b>{jc['up']}%が前職より賃金が増加</b>(うち1割以上の増加が{jc['up10']}%)、減少は{jc['down']}%でした。全年齢の増加割合{stats['job_change_wage']['rows'][0]['up']}%より高く、この年代は転職で上がる側に回りやすい年代です。</p><p><a class='btn' href='/tenshoku/up/'>年齢別・転職で上がる確率を見る</a></p>"})
    curve = ""
    for k, b in enumerate(stats["nta_age_avg"]["brackets"][1:9], start=1):
        style = ' style="font-weight:600"' if b == br else ''
        curve += f"<tr{style}><td>{b}</td><td>{man(stats['nta_age_avg']['male'][k]/10)}</td><td>{man(stats['nta_age_avg']['female'][k]/10)}</td><td>{man(stats['nta_age_avg']['all'][k]/10)}</td></tr>"
    sections.append({"h2": "同世代の年収カーブ(国税庁・平均給与)", "html": "<table><thead><tr><th>年齢階層</th><th>男性</th><th>女性</th><th>男女計</th></tr></thead><tbody>" + curve + "</tbody></table>"})
    links = [{"name": f"{a}歳", "url": f"/age/{a}/"} for a in AGES if a != age]
    if gender == "all": links = [{"name": f"{age}歳 男性", "url": f"/age/{age}/male/"}, {"name": f"{age}歳 女性", "url": f"/age/{age}/female/"}] + links
    else: links = [{"name": f"{age}歳 男女計", "url": f"/age/{age}/"}, {"name": f"{age}歳 {'女性' if gender=='male' else '男性'}", "url": f"/age/{age}/{'female' if gender=='male' else 'male'}/"}] + links
    path = f"/age/{age}/" + ("" if gender == "all" else f"{gender}/")
    return dict(path=path, page=dict(title=title, h1=f"{age}歳{gl}の平均年収・中央値と『上位何%』診断", description=f"{age}歳{gl}の平均年収{man(mean)}・中央値{man(med)}(推計)。国税庁・厚労省の統計で年収分布と同世代の中での位置、転職で上がった人の割合を解説。",
        lead=lead, crumbs=[{"name": "年齢別の年収", "url": "/age/"}], kpis=[{"label": "平均年収", "value": man(mean), "sub": "国税庁ベース・補間"}, {"label": "中央値(推計)", "value": man(med), "sub": "対数正規モデル"}, {"label": "月給(所定内)", "value": f"{monthly/10:.1f}万円", "sub": f"厚労省 {br}"}],
        tool_js="income", tool_preset={"age": age, "gender": gender}, sections=sections,
        og={"kicker": f"{age}歳{'' if gender=='all' else '・'+gl}の年収", "big": f"中央値 {man(med)}", "sub": f"平均は{man(mean)}。あなたは上位何%?"}, links=links, links_title="ほかの年齢を見る",
        sources=SRC(stats, NTA, NTA3, MHLW, KOYO), method_note="平均は国税庁の5歳階級を1歳刻みに線形補間。中央値と分布は給与階級別分布に当てはめた対数正規分布からの推計で、実測の中央値ではありません。",
        jsonld={"@context": "https://schema.org", "@type": "Dataset", "name": f"{age}歳{gl}の年収統計", "description": "国税庁・厚労省の公的統計からの推計", "license": "https://www.e-stat.go.jp/terms-of-use"}))

def savings_page(cfg, stats, model, decade):
    jf = stats["jflec_assets"]; key = f"{decade}代"; sg = jf["single"][key]; cp = jf["couple"].get(key)
    title = f"{decade}代の貯金額の平均・中央値はいくら? 『貯金ゼロ』の割合と上位何%診断"
    kpis = [{"label": "単身・平均(ゼロ含む)", "value": man(sg["mean_incl"]), "sub": "J-FLEC 2025"}, {"label": "単身・中央値(ゼロ含む)", "value": man(sg["median_incl"]), "sub": "真ん中の人"}, {"label": "単身・貯金ゼロ", "value": f"{sg['none_rate']}%", "sub": "金融資産非保有"}]
    if cp: kpis.append({"label": "二人以上世帯・中央値", "value": man(cp["median_incl"]), "sub": "ゼロ含む"})
    lead = (f"{decade}代の単身世帯の金融資産は、平均 <b>{man(sg['mean_incl'])}</b> に対して中央値は <b>{man(sg['median_incl'])}</b>。"
            f"平均と中央値がここまで離れるのは、<b>{sg['none_rate']}%が貯金ゼロ</b>で、一方に数千万円の人がいるからです。『みんな貯めている』という感覚は平均値の錯覚で、真ん中の人は{man(sg['median_incl'])}です。")
    secs = [
        {"h2": f"{decade}代の貯金: 平均・中央値・ゼロの割合", "html": f"<table><thead><tr><th>世帯</th><th>平均(ゼロ含む)</th><th>中央値(ゼロ含む)</th><th>貯金ゼロ</th><th>貯金がある人の中央値</th></tr></thead><tbody><tr><td>単身</td><td>{man(sg['mean_incl'])}</td><td>{man(sg['median_incl'])}</td><td>{sg['none_rate']}%</td><td>{man(sg['median_holders']) if sg.get('median_holders') else '—'}</td></tr>" + (f"<tr><td>二人以上</td><td>{man(cp['mean_incl'])}</td><td>{man(cp['median_incl'])}</td><td>{cp['none_rate'] or '—'}{'%' if cp['none_rate'] else ''}</td><td>{man(cp['median_holders']) if cp.get('median_holders') else '—'}</td></tr>" if cp else "") + "</tbody></table><p class='muted'>金融資産=預貯金(日常の出し入れ分を除く)+株式・投信・保険など。J-FLEC「家計の金融行動に関する世論調査」2025年。二次引用の値を含み、一次資料の公表後に更新します。</p>"},
        {"h2": "『年齢×10万円』は本当か", "html": f"<p>よく言われる「30歳で300万円」は、{decade}代単身の中央値{man(sg['median_incl'])}からすると上位側の水準です。下の診断で、自分の貯金額が同世代の中で上位何%かを確認できます。</p>"},
        {"h2": "貯金を増やす前に手取りを知る", "html": "<p>貯金額の差の大半は収入の差ではなく『固定費の差』です。同世代の年収の位置は <a href='/age/'>年齢別の年収</a> で確認できます。</p>"},
    ]
    return dict(path=f"/savings/{decade}s/", page=dict(title=title, h1=f"{decade}代の貯金額: 平均・中央値・貯金ゼロの割合", description=f"{decade}代単身の貯金は平均{man(sg['mean_incl'])}・中央値{man(sg['median_incl'])}、{sg['none_rate']}%が貯金ゼロ(J-FLEC 2025)。同世代の中での位置を診断。",
        lead=lead, crumbs=[{"name": "年齢別の貯金", "url": "/savings/"}], kpis=kpis, tool_js="savings", tool_preset={"decade": decade}, sections=secs,
        links=[{"name": "20代の貯金", "url": "/savings/20s/"}, {"name": "30代の貯金", "url": "/savings/30s/"}] + [{"name": f"{a}歳の年収", "url": f"/age/{a}/"} for a in (25, 28, 30, 32, 35)],
        sources=SRC(stats, JF), method_note="診断の分布は『非保有の割合』と『保有者の中央値・平均』から対数正規分布を当てはめた推計です。"))

def tenshoku_pages(cfg, stats, model):
    q = stats["mhlw_quantiles"]; out = []
    rows = "".join(f"<tr><td>{sz}</td><td>{q['all'][sz]['median']:.1f}</td><td>{q['male'][sz]['median']:.1f}</td><td>{q['female'][sz]['median']:.1f}</td><td>{q['all'][sz]['d9']:.1f}</td></tr>" for sz in ("大企業", "中企業", "小企業", "計"))
    out.append(dict(path="/tenshoku/scale/", page=dict(title="大企業と中小企業で月給はいくら違う? 企業規模別の中央値と上位10%", h1="企業規模別の月給: 大企業・中企業・小企業の中央値", description="厚労省 賃金構造基本統計調査(令和7年)の企業規模別 所定内給与の中央値・上位10%を男女別に一覧。転職で企業規模を変えたときの目安。",
        lead=f"所定内給与(月額)の中央値は大企業 <b>{q['all']['大企業']['median']:.1f}千円</b>、中企業 {q['all']['中企業']['median']:.1f}千円、小企業 {q['all']['小企業']['median']:.1f}千円。大企業と小企業の中央値の差は月{q['all']['大企業']['median']-q['all']['小企業']['median']:.1f}千円、年収換算で賞与込みならおよそ{(q['all']['大企業']['median']-q['all']['小企業']['median'])*14/10:.0f}万円の差です。",
        crumbs=[{"name": "転職と年収", "url": "/tenshoku/"}], sections=[{"h2": "企業規模別 所定内給与(千円/月)", "html": f"<table><thead><tr><th>規模</th><th>中央値(計)</th><th>男性 中央値</th><th>女性 中央値</th><th>上位10%(計)</th></tr></thead><tbody>{rows}</tbody></table><p class='muted'>大企業=常用労働者1,000人以上、中企業=100〜999人、小企業=10〜99人。</p>"},
            {"h2": "上位10%の壁は企業規模で決まる", "html": f"<p>上位10%(第9・十分位数)は大企業{q['all']['大企業']['d9']:.1f}千円に対し小企業{q['all']['小企業']['d9']:.1f}千円。同じ能力でも所属企業の規模で天井が変わるため、20代後半の転職では『職種』より『企業規模』の方が年収への効き目が大きいケースが多くなります。</p>"}],
        links=[{"name": "転職で年収が上がる確率", "url": "/tenshoku/up/"}, {"name": "学歴別の初任給", "url": "/tenshoku/gakureki/"}, {"name": "役職別の月給", "url": "/tenshoku/yakushoku/"}], sources=SRC(stats, MHLW), method_note="所定内給与は残業代・賞与を含まない月額。")))
    ng = stats["mhlw_new_grad"]["rows"]
    out.append(dict(path="/tenshoku/gakureki/", page=dict(title="新卒の初任給はいくら? 学歴別(大学・大学院・高専・専門・高校)の最新値", h1="学歴別の初任給(令和7年)", description="厚労省 賃金構造基本統計調査(令和7年)の新規学卒者の初任給を学歴別・男女別に一覧。",
        lead=f"大卒の初任給は月 <b>{ng[1]['all']:.1f}千円</b>、大学院卒 {ng[0]['all']:.1f}千円、高卒 {ng[4]['all']:.1f}千円。大卒と高卒の差は月{ng[1]['all']-ng[4]['all']:.1f}千円です。",
        crumbs=[{"name": "転職と年収", "url": "/tenshoku/"}], sections=[{"h2": "学歴別 初任給(千円/月)", "html": "<table><thead><tr><th>学歴</th><th>男女計</th><th>男性</th><th>女性</th></tr></thead><tbody>" + "".join(f"<tr><td>{r['name']}</td><td>{r['all']:.1f}</td><td>{r['male']:.1f}</td><td>{r['female']:.1f}</td></tr>" for r in ng) + "</tbody></table>"},
            {"h2": "初任給から見た『22歳の位置』", "html": f"<p>大卒初任給{ng[1]['all']:.1f}千円×12か月は約{ng[1]['all']*12/10:.0f}万円。賞与を加えた年収は300万円前後が多く、<a href='/age/22/'>22歳の年収分布</a>で位置を確認できます。</p>"}],
        links=[{"name": "22歳の年収", "url": "/age/22/"}, {"name": "23歳の年収", "url": "/age/23/"}, {"name": "企業規模別の月給", "url": "/tenshoku/scale/"}], sources=SRC(stats, MHLW), method_note="")))
    ps = stats["mhlw_position"]["rows"]
    out.append(dict(path="/tenshoku/yakushoku/", page=dict(title="係長・課長・部長の月給はいくら? 役職別の給与と平均年齢", h1="役職別の月給(令和7年)", description="厚労省 賃金構造基本統計調査(令和7年)の役職別 所定内給与と平均年齢。",
        lead=f"非役職者 {ps[3]['all']:.1f}千円に対し、係長級 {ps[2]['all']:.1f}千円(平均{ps[2]['age']}歳)、課長級 {ps[1]['all']:.1f}千円({ps[1]['age']}歳)、部長級 {ps[0]['all']:.1f}千円({ps[0]['age']}歳)。",
        crumbs=[{"name": "転職と年収", "url": "/tenshoku/"}], sections=[{"h2": "役職別 所定内給与(千円/月)", "html": "<table><thead><tr><th>役職</th><th>男女計</th><th>男性</th><th>女性</th><th>平均年齢</th></tr></thead><tbody>" + "".join(f"<tr><td>{r['name']}</td><td>{r['all']:.1f}</td><td>{r['male']:.1f}</td><td>{r['female']:.1f}</td><td>{r['age']}歳</td></tr>" for r in ps) + "</tbody></table>"}],
        links=[{"name": "企業規模別の月給", "url": "/tenshoku/scale/"}, {"name": "転職で年収が上がる確率", "url": "/tenshoku/up/"}], sources=SRC(stats, MHLW), method_note="雇用期間の定めのない一般労働者。")))
    di = stats["job_change_di"]; yrs = sorted(di["rows"])
    out.append(dict(path="/tenshoku/di/", page=dict(title="転職で年収が上がる人は増えている? 年齢別の賃金変動D.I. 2015〜2023", h1="転職による賃金変動D.I.(年齢別・年次推移)", description="JILPTユースフル労働統計の転職による賃金変動D.I.(1割以上増えた割合−1割以上減った割合)を年齢別に2015〜2023年で一覧。",
        lead=f"2023年のD.I.は20〜24歳が <b>+{di['rows']['2023'][1]}</b>、25〜29歳が <b>+{di['rows']['2023'][2]}</b> で、年齢計の+{di['rows']['2023'][0]}を大きく上回ります。50〜54歳は{di['rows']['2023'][7]}とマイナス。転職で年収が上がるかどうかは、職種より『年齢』で決まる部分が大きいことが分かります。",
        crumbs=[{"name": "転職と年収", "url": "/tenshoku/"}], sections=[{"h2": "年齢階級別 D.I.(ポイント)", "html": "<table><thead><tr><th>年</th>" + "".join(f"<th>{c}</th>" for c in di["cols"]) + "</tr></thead><tbody>" + "".join(f"<tr><td>{y}</td>" + "".join(f"<td>{v:+.1f}</td>" for v in di["rows"][y]) + "</tr>" for y in yrs) + "</tbody></table><p class='muted'>D.I.=転職で賃金が1割以上増加した人の割合−1割以上減少した人の割合。資料: 厚労省「雇用動向調査」をJILPTが集計。</p>"}],
        links=[{"name": "転職で年収が上がる確率(診断)", "url": "/tenshoku/up/"}, {"name": "28歳の年収", "url": "/age/28/"}, {"name": "30歳の年収", "url": "/age/30/"}], sources=SRC(stats, JIL, KOYO), method_note="")))
    return out

def hub_pages(cfg, stats, model):
    out = []
    out.append(dict(path="/age/", page=dict(title="年齢別の平均年収・中央値一覧(22〜39歳・男女別)", h1="年齢別の年収(22〜39歳)", description="22歳から39歳まで1歳刻みの平均年収と中央値(推計)を男女別に一覧。", lead="年齢をタップすると、その年齢の年収分布と『上位何%』診断が開きます。", crumbs=[],
        sections=[{"h2": "1歳刻みの平均年収(推計)", "html": "<table><thead><tr><th>年齢</th><th>男女計</th><th>男性</th><th>女性</th></tr></thead><tbody>" + "".join(f"<tr><td><a href='/age/{a}/'>{a}歳</a></td><td>{man(model['income']['all']['mean_by_age'][str(a)])}</td><td><a href='/age/{a}/male/'>{man(model['income']['male']['mean_by_age'][str(a)])}</a></td><td><a href='/age/{a}/female/'>{man(model['income']['female']['mean_by_age'][str(a)])}</a></td></tr>" for a in AGES) + "</tbody></table>"}],
        links=[{"name": "年収 上位何%診断", "url": "/age/income/"}, {"name": "都道府県別の年収", "url": "/pref/"}, {"name": "職種別の年収", "url": "/job/"}], sources=SRC(stats, NTA), method_note="国税庁の5歳階級平均を1歳刻みに線形補間した推計値。")))
    out.append(dict(path="/savings/", page=dict(title="年齢別の貯金額(20代・30代)", h1="年齢別の貯金額", description="20代・30代の貯金の平均・中央値・貯金ゼロの割合。", lead="", crumbs=[], sections=[{"h2": "年代を選ぶ", "html": "<ul><li><a href='/savings/20s/'>20代の貯金</a></li><li><a href='/savings/30s/'>30代の貯金</a></li></ul>"}], links=[{"name": "貯金 上位何%診断", "url": "/savings/savings/"}], sources=SRC(stats, JF), method_note="")))
    out.append(dict(path="/tenshoku/", page=dict(title="転職と年収: 上がる確率・企業規模・学歴・役職", h1="転職と年収", description="転職で年収が上がった人の割合、企業規模・学歴・役職による給与差。", lead="", crumbs=[], sections=[{"h2": "ページ一覧", "html": "<ul><li><a href='/tenshoku/up/'>転職で年収が上がる確率(年齢別)</a></li><li><a href='/tenshoku/di/'>賃金変動D.I.の年次推移</a></li><li><a href='/tenshoku/scale/'>企業規模別の月給</a></li><li><a href='/tenshoku/gakureki/'>学歴別の初任給</a></li><li><a href='/tenshoku/yakushoku/'>役職別の月給</a></li></ul>"}], links=[], sources=SRC(stats, MHLW, KOYO), method_note="")))
    return out

def share_pages(cfg, stats, model):
    """シェアURLの受け皿。noindex・広告なし・金額なし。友だちがそのまま診断できる"""
    g_ = cfg.get("guardrails", {}); buckets = g_.get("share_buckets", [1, 3, 5, 10, 15, 20, 25, 30, 40, 50]); lo, hi = g_.get("share_age_range", [20, 39])
    GW = {"all": "", "male": "・男性", "female": "・女性"}; out = []
    for age in range(lo, hi + 1):
        for g in ("all", "male", "female"):
            mean = model["income"][g]["mean_by_age"][str(age)]; s_ = model["income"][g]["sigma_age"]; med = exp(log(mean) - s_ * s_ / 2)
            for b in buckets + ["mid"]:
                if b == "mid":
                    h1 = f"{age}歳{GW[g]}の年収、真ん中の人は{man(med)}"; og = {"kicker": f"{age}歳{GW[g]}の", "big": f"中央値は{man(med)}", "sub": "「平均」より低いのが本当の真ん中"}
                    lead = f"{age}歳{GW[g]}の平均年収は{man(mean)}ですが、ちょうど真ん中の人(中央値)は<b>{man(med)}</b>(推計)。平均は一部の高年収層に引き上げられています。"
                else:
                    h1 = f"{age}歳{GW[g]}で年収 上位{b}%以内"; og = {"kicker": f"{age}歳{GW[g]}で", "big": f"年収 上位{b}%以内", "sub": f"同い年の{round(100/b)}人に1人の水準" if b <= 10 else "同世代の上位層", "accent": True}
                    p_ = None
                    for inc in range(100, 3000, 5):
                        if (1 - income_percentile(model, g, age, inc)[0]) * 100 <= b: p_ = inc; break
                    lead = f"友だちの年収は、{age}歳{GW[g]}の中で<b>上位{b}%以内</b>でした。{age}歳{GW[g]}で上位{b}%に入るには、年収およそ<b>{man(p_)}</b>以上が目安です(推計)。"
                out.append(dict(path=f"/s/i/{age}/{g}/{b}/", template="share.html", page=dict(title=h1, h1=h1, description=f"{age}歳{GW[g]}の年収の分布から、同世代の中での位置を10秒で診断。", lead=lead, noindex=True, og=og,
                    tool_js="income", tool_preset={"age": age, "gender": g}, more_url=f"/age/{age}/" + ("" if g == "all" else f"{g}/"), more_label=f"{age}歳{GW[g]}の年収分布を詳しく見る")))
    for dec in (20, 30):
        for hh, hl in (("single", "単身"), ("couple", "二人以上")):
            p = model["savings"][f"{hh}_{dec}s"]
            for b in buckets + ["mid"]:
                if b == "mid": h1 = f"{dec}代{hl}世帯の貯金、真ん中は{man(p['median_incl'])}"; og = {"kicker": f"{dec}代・{hl}世帯の", "big": f"貯金の真ん中は{man(p['median_incl'])}", "sub": f"{p['none_rate']*100:.0f}%は貯金ゼロ"}
                else: h1 = f"{dec}代{hl}世帯で貯金 上位{b}%以内"; og = {"kicker": f"{dec}代・{hl}世帯で", "big": f"貯金 上位{b}%以内", "sub": "同世代の分布から推計", "accent": True}
                out.append(dict(path=f"/s/s/{dec}/{hh}/{b}/", template="share.html", page=dict(title=h1, h1=h1, description=f"{dec}代の貯金の分布から、同世代の中での位置を診断。", noindex=True, og=og,
                    lead=f"{dec}代{hl}世帯の貯金は、中央値が<b>{man(p['median_incl'])}</b>、<b>{p['none_rate']*100:.0f}%が貯金ゼロ</b>です(J-FLEC 2025年調査から推計)。", tool_js="savings", tool_preset={"decade": dec, "hh": hh},
                    more_url=f"/savings/{dec}s/", more_label=f"{dec}代の貯金の実態を詳しく見る")))
    return out

def home_page(cfg, stats, model, data):
    """トップ: ヒーローの分布図・年齢チップ・ランキング・数字タイルの元データ"""
    P, J = data.get("estat_pref"), data.get("estat_job")
    # ヒーローの分布図: 25歳男女計の年収帯別の割合(推計)
    g = model["income"]["all"]; mean = g["mean_by_age"]["25"]; s_ = g["sigma_age"]; mu = log(mean) - s_ * s_ / 2
    edges = list(range(100, 651, 55)); shares = []   # 等幅(55万円刻み)の10本
    for lo, hi in zip(edges[:-1], edges[1:]):
        shares.append(Phi((log(hi) - mu) / s_) - Phi((log(lo) - mu) / s_))
    mx = max(shares); me = 6
    bars = [{"h": round(12 + 208 * v / mx), "me": i == me} for i, v in enumerate(shares)]
    labels = [{"i": i, "t": str(edges[i])} for i in (0, 2, 4, 6, 8)] + [{"i": 9, "t": f"{edges[10]}"}]
    H = {"bars": bars, "me_index": me, "me_h": bars[me]["h"], "bar_labels": labels, "viz_caption": "25歳の年収分布(万円・推計)",
         "tool_en": {"income": "Income", "savings": "Savings", "up": "Career", "zangyo": "Overtime"},
         "tool_desc": {"income": "年齢・性別・年収を入れると、同い年の中で上位何%かがわかります。都道府県と職種でも補正できます。",
                       "savings": "20代・30代の貯金の中央値と『貯金ゼロ』の割合から、あなたの位置を出します。",
                       "up": "転職して年収が上がった人の割合を、年齢別に厚生労働省のデータで見られます。",
                       "zangyo": "先月の残業時間を、同じ業種・同じ年代の平均とくらべます。月収を入れれば時給換算も。"},
         "ages": [{"age": a, "mean": round(model["income"]["all"]["mean_by_age"][str(a)])} for a in AGES], "rankings": [], "facts": []}
    if P:
        H["year"] = P["_meta"]["year"]
        ps = sorted(P["prefs"], key=lambda p: -p["data"]["all"]["ages"][2]["計"]["annual"]); v = lambda p: round(p["data"]["all"]["ages"][2]["計"]["annual"] / 10)
        H["rankings"].append({"title": "都道府県ランキング", "en": "Prefecture", "icon": "pref", "url": "/pref/", "vs_url": f"/pref/#vs={ps[0]['slug']},{ps[2]['slug']}",
            "top": [{"name": p["name"], "v": v(p), "url": f"/pref/{p['slug']}/25-29/"} for p in ps[:3]], "last": {"name": ps[-1]["name"], "v": v(ps[-1]), "url": f"/pref/{ps[-1]['slug']}/25-29/"}})
        H["facts"].append({"num": v(ps[0]) - v(ps[-1]), "unit": "万円", "label": f"25〜29歳の年収、{ps[0]['name']}と{ps[-1]['name']}の差", "src": f"厚生労働省 賃金構造基本統計調査({P['_meta']['year']}年)から推計", "url": "/pref/"})
    if J and P:
        js = [j for j in J["jobs"] if j["name"] != "不詳" and (j["total"]["計"] or {}).get("workers10", 0) >= 300 and (j["ages"][2]["計"] or {}).get("workers10", 0) >= 30]
        js.sort(key=lambda j: -j["ages"][2]["計"]["annual"]); v = lambda j: round(j["ages"][2]["計"]["annual"] / 10)
        H["rankings"].append({"title": "職種ランキング", "en": "Occupation", "icon": "job", "url": "/job/", "vs_url": "/job/",
            "top": [{"name": j["name"], "v": v(j), "url": f"/job/{j['slug']}/"} for j in js[:3]], "last": {"name": js[-1]["name"], "v": v(js[-1]), "url": f"/job/{js[-1]['slug']}/"}})
    jc = next(r for r in stats["job_change_wage"]["rows"] if r["age"] == "25〜29歳"); sv = stats["jflec_assets"]["single"]["20代"]
    H["facts"] = [{"num": sv["none_rate"], "unit": "%", "label": "20代・単身で貯金ゼロの人", "src": "J-FLEC 家計の金融行動に関する世論調査(2025年)", "url": "/savings/20s/"},
                  {"num": jc["up"], "unit": "%", "label": "25〜29歳で転職して年収が上がった人", "src": f"厚生労働省 雇用動向調査({stats['job_change_wage']['period']})", "url": "/tenshoku/up/"}] + H["facts"]
    I = data.get("estat_ind")
    if I:
        rec = lambda x: x["data"]["all"]["学歴計"]["ages"][2]
        inds = [x for x in I["industries"] if x["slug"] != "all"]; t = max(inds, key=lambda x: rec(x)["overtime"]); l = min(inds, key=lambda x: rec(x)["overtime"])
        H["facts"].append({"num": round(rec(t)["overtime"] / max(1, rec(l)["overtime"]), 1), "unit": "倍", "label": f"25〜29歳の残業、{t['name']}と{l['name']}の差", "src": f"厚生労働省 賃金構造基本統計調査({I['_meta']['year']}年)", "url": "/zangyo/"})
    H["hero_variants"] = cfg.get("hero_variants", [])
    H["seo_h1"] = "年齢別の平均年収・中央値を同世代と比較|年収・貯金・残業の上位何%診断"
    H["points"] = [
        {"k": "年齢別の平均年収と中央値", "d": "22〜39歳を1歳刻みで。男女別の年収分布も", "url": "/age/"},
        {"k": "年収 上位何%診断", "d": "同い年100人中、上から何番目かを10秒で", "url": "/age/income/"},
        {"k": "都道府県別の年収ランキング", "d": "47都道府県の20代・30代を男女別・企業規模別に", "url": "/pref/"},
        {"k": "職種別の年収ランキング", "d": "約140職種の年齢別年収と残業時間", "url": "/job/"},
        {"k": "20代・30代の貯金の平均と中央値", "d": "貯金ゼロの割合と、同世代の中での位置", "url": "/savings/"},
        {"k": "業種別の残業時間", "d": "残業が多い業種・少ない業種と時給換算", "url": "/zangyo/"},
        {"k": "転職で年収が上がる確率", "d": "年齢別に上がった人・下がった人の割合", "url": "/tenshoku/up/"},
        {"k": "新卒の初任給と役職別の月給", "d": "学歴別の初任給、係長・課長・部長の月給", "url": "/tenshoku/gakureki/"},
    ]
    return dict(path="/", template="home_compare.html", page=dict(title=f"{cfg['site_name']}|同い年の中で、年収と貯金は上位何%?", description=cfg["description"], is_home=True, home=H, hide_sticky=False,
        og={"kicker": "同い年の中で、", "big": "あなたは何番目?", "sub": "年収・貯金を公的統計でくらべる"},
        jsonld=[{"@context": "https://schema.org", "@type": "WebSite", "name": cfg["site_name"], "url": cfg["base_url"], "description": cfg["description"]},
                {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
                    {"@type": "Question", "name": "平均年収と中央値はどう違う?", "acceptedAnswer": {"@type": "Answer", "text": "平均は一部の高年収の人に引き上げられます。中央値はちょうど真ん中の人の年収で、同世代の実感に近いのは中央値です。"}},
                    {"@type": "Question", "name": "どのデータを使っている?", "acceptedAnswer": {"@type": "Answer", "text": "国税庁「民間給与実態統計調査」、厚生労働省「賃金構造基本統計調査」「雇用動向調査」、J-FLEC「家計の金融行動に関する世論調査」の公表値から推計しています。"}},
                    {"@type": "Question", "name": "入力した年収は保存される?", "acceptedAnswer": {"@type": "Answer", "text": "入力した年収・月収・貯金額はお使いの端末の中だけで計算し、運営者のサーバーやアクセス解析には送信しません。"}}]}]))

def extra_pages(cfg, data, tools, articles):
    stats, model = data["stats"], data["model"]
    pages = hub_pages(cfg, stats, model)
    for a in AGES:
        for g in ("all", "male", "female"):
            pages.append(age_page(cfg, stats, model, a, g))
    pages += [savings_page(cfg, stats, model, 20), savings_page(cfg, stats, model, 30)]
    pages += tenshoku_pages(cfg, stats, model)
    import importlib.util
    spec = importlib.util.spec_from_file_location("pages_estat", os.path.join(os.path.dirname(__file__), "pages_estat.py")); pe = importlib.util.module_from_spec(spec); spec.loader.exec_module(pe)
    pages += pe.extra_pages(data, articles)
    spec = importlib.util.spec_from_file_location("pages_zangyo", os.path.join(os.path.dirname(__file__), "pages_zangyo.py")); pz = importlib.util.module_from_spec(spec); spec.loader.exec_module(pz)
    if data.get("estat_ind"): pages += pz.zangyo_pages(data["estat_ind"], data.get("estat_job"), articles)
    spec = importlib.util.spec_from_file_location("pages_card", os.path.join(os.path.dirname(__file__), "pages_card.py")); pcard = importlib.util.module_from_spec(spec); spec.loader.exec_module(pcard)
    pages += pcard.card_pages(data.get("cards"))
    pages += share_pages(cfg, stats, model)
    pages.append(home_page(cfg, stats, model, data))
    # ハブには同カテゴリの記事を出す
    for pg in pages:
        key = pg["path"].strip("/")
        if key in ("age", "savings", "tenshoku"):
            pg["page"]["articles"] = [a for a in articles if a.get("category") == key][:8]
    return pages
