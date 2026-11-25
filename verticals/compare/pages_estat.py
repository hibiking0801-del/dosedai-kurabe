"""e-Stat(賃金構造基本統計調査)由来のページ群
- /pref/                     都道府県ランキング(20〜39歳)
- /pref/{slug}/              都道府県ハブ(年齢カーブ・企業規模・男女差)
- /pref/{slug}/{bracket}/    都道府県×年齢階級(20-24 / 25-29 / 30-34 / 35-39)
- /job/                      職種ランキング(25〜29歳・30〜34歳)
- /job/{slug}/               職種ハブ(年齢カーブ・企業規模・近い年収の職種)
"""
from __future__ import annotations
import json

BR = [(1, "20-24", "20〜24歳", 22), (2, "25-29", "25〜29歳", 27), (3, "30-34", "30〜34歳", 32), (4, "35-39", "35〜39歳", 37)]
G = {"all": "男女計", "male": "男性", "female": "女性"}
SIZES = ["1000人以上", "100〜999人", "10〜99人"]
MIN_W = 30   # 十人単位。300人未満のセルは『標本少』扱い
man = lambda k: f"{k/10:,.0f}万円"          # 千円 → 万円表記
sen = lambda k: f"{k:,.1f}千円"

def cell(r, key="annual"):
    if not r or r.get(key) is None: return "—"
    if (r.get("workers10") or 0) < MIN_W: return "<span class='muted'>標本少</span>"
    return man(r[key]) if key in ("annual", "bonus") else sen(r[key])

def ranks(P, ai, g):
    vals = sorted(((p["data"][g]["ages"][ai]["計"]["annual"], p["slug"]) for p in P["prefs"]), reverse=True)
    return {slug: i + 1 for i, (_, slug) in enumerate(vals)}

def src(P):
    return [{"name": f"厚生労働省 賃金構造基本統計調査({P['_meta']['year']}年) 都道府県別・職種別(e-Stat)", "url": P["_meta"]["url"]}]

METHOD = "推計年収=きまって支給する現金給与額(残業代込みの月給)×12+年間賞与その他特別給与額。常用労働者10人以上の事業所の一般労働者(短時間労働者を除く)。全国値は47都道府県を労働者数で加重平均した値で、厚労省公表の全国値と一致することを確認済み。"

def breakdown(r, n):
    def row(label, key, fmt, nat=True, bold=False):
        cells = "".join("<td>" + ("<b>" if bold else "") + fmt(r[g][key]) + ("</b>" if bold else "") + "</td>" for g in G)
        return "<tr><td>" + label + "</td>" + cells + "<td>" + (fmt(n["all"][key]) if nat else "—") + "</td></tr>"
    return ("<table><thead><tr><th></th><th>男女計</th><th>男性</th><th>女性</th><th>全国(男女計)</th></tr></thead><tbody>"
            + row("月給(残業代込み)", "kimatte", sen) + row("うち所定内給与", "shoteinai", sen, nat=False)
            + row("年間賞与", "bonus", man) + row("推計年収", "annual", man, bold=True) + "</tbody></table>")

def vs_widget(kind, items, default, brackets):
    data = json.dumps({"kind": kind, "items": items, "default": default, "brackets": brackets}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    title = "都道府県で年収対決" if kind == "pref" else "職種で年収対決"
    return f'<section class="vs-wrap"><h2>{title}</h2><div class="vs" data-vs="vs-data-{kind}"><div class="skel" aria-hidden="true"><i></i><i></i><i class="b"></i></div></div><script type="application/json" id="vs-data-{kind}">{data}</script></section>'

def pref_pages(P, articles):
    out, nat = [], P["national"]
    rk = {(ai, g): ranks(P, ai, g) for ai, *_ in BR for g in G}
    vs_items = [{"slug": p["slug"], "name": p["name"], "v": {g: [round(p["data"][g]["ages"][ai]["計"]["annual"] / 10) for ai, *_ in BR] for g in G},
                 "rank": {g: [rk[(ai, g)][p["slug"]] for ai, *_ in BR] for g in G}} for p in P["prefs"]]
    byslug = {p["slug"]: p for p in P["prefs"]}
    # ランキングハブ
    rows = ""
    for p in sorted(P["prefs"], key=lambda p: -p["data"]["all"]["ages"][2]["計"]["annual"]):
        d = p["data"]
        rows += f"<tr><td>{rk[(2,'all')][p['slug']]}</td><td><a href='/pref/{p['slug']}/'>{p['name']}</a></td>" + "".join(f"<td><a href='/pref/{p['slug']}/{b}/'>{man(d['all']['ages'][ai]['計']['annual'])}</a></td>" for ai, b, _, _ in BR) + "</tr>"
    top, bot = sorted(P["prefs"], key=lambda p: -p["data"]["all"]["ages"][2]["計"]["annual"])[0], sorted(P["prefs"], key=lambda p: p["data"]["all"]["ages"][2]["計"]["annual"])[0]
    t25, b25 = top["data"]["all"]["ages"][2]["計"]["annual"], bot["data"]["all"]["ages"][2]["計"]["annual"]
    out.append(dict(path="/pref/", page=dict(title=f"都道府県別 20代・30代の平均年収ランキング({P['_meta']['year']}年・47都道府県)", h1="都道府県別 20代・30代の平均年収ランキング",
        description=f"25〜29歳の推計年収は{top['name']}が{man(t25)}で1位、{bot['name']}が{man(b25)}で最下位。47都道府県の20〜39歳の年収を年齢階級別に一覧。",
        lead=f"25〜29歳の推計年収(男女計)は1位の{top['name']} <b>{man(t25)}</b> と47位の{bot['name']} <b>{man(b25)}</b> で <b>{man(t25-b25)}</b> の差があります。全国平均は{man(nat['all'][2]['annual'])}です。",
        widget_html=vs_widget("pref", vs_items, "tokyo,aichi", [l for _, _, l, _ in BR]),
        og={"kicker": "都道府県別 25〜29歳の推計年収", "big": f"1位 {top['name']} {man(t25)}", "sub": f"47位 {bot['name']} {man(b25)}。差は{man(t25-b25)}"},
        crumbs=[], sections=[{"h2": "47都道府県 年齢階級別の推計年収(男女計・25〜29歳の順)", "html": "<table><thead><tr><th>順位</th><th>都道府県</th>" + "".join(f"<th>{l}</th>" for _, _, l, _ in BR) + f"</tr></thead><tbody>{rows}</tbody></table><p class='muted'>全国: " + " / ".join(f"{l} {man(nat['all'][ai]['annual'])}" for ai, _, l, _ in BR) + "</p>"}],
        articles=[a for a in articles if a.get("category") == "pref"][:8], links=[{"name": "職種別の年収ランキング", "url": "/job/"}, {"name": "年収 上位何%診断", "url": "/age/income/"}],
        sources=src(P), method_note=METHOD)))
    for p in P["prefs"]:
        d, s = p["data"], p["slug"]; peers = [q for q in P["prefs"] if q["region"] == p["region"] and q["slug"] != s]
        curve = "".join(f"<tr><td><a href='/pref/{s}/{b}/'>{l}</a></td><td>{cell(d['all']['ages'][ai]['計'])}</td><td>{cell(d['male']['ages'][ai]['計'])}</td><td>{cell(d['female']['ages'][ai]['計'])}</td><td>{man(nat['all'][ai]['annual'])}</td></tr>" for ai, b, l, _ in BR)
        curve += "".join(f"<tr><td>{P['_meta']['ages'][ai]}</td><td>{cell(d['all']['ages'][ai]['計'])}</td><td>{cell(d['male']['ages'][ai]['計'])}</td><td>{cell(d['female']['ages'][ai]['計'])}</td><td>{man(nat['all'][ai]['annual'])}</td></tr>" for ai in (5, 6, 7, 8))
        a25, a30 = d["all"]["ages"][2]["計"]["annual"], d["all"]["ages"][3]["計"]["annual"]
        sizes = "".join(f"<tr><td>{sz}</td>" + "".join(f"<td>{cell(d['all']['ages'][ai][sz])}</td>" for ai, *_ in BR) + "</tr>" for sz in SIZES)
        peer_rows = "".join(f"<tr><td><a href='/pref/{q['slug']}/'>{q['name']}</a></td><td>{man(q['data']['all']['ages'][2]['計']['annual'])}</td><td>{man(q['data']['all']['ages'][3]['計']['annual'])}</td><td>{rk[(2,'all')][q['slug']]}位</td></tr>" for q in [p] + peers)
        diff = a25 - nat["all"][2]["annual"]
        out.append(dict(path=f"/pref/{s}/", page=dict(title=f"{p['name']}の20代・30代の平均年収はいくら? 年齢別・男女別・企業規模別({P['_meta']['year']}年)", h1=f"{p['name']}の年齢別 平均年収",
            description=f"{p['name']}の25〜29歳の推計年収は{man(a25)}(全国{rk[(2,'all')][s]}位)、30〜34歳は{man(a30)}。男女別・企業規模別の年収と全国平均との差を厚労省の統計で解説。",
            lead=f"{p['name']}の25〜29歳の推計年収は <b>{man(a25)}</b>(47都道府県中{rk[(2,'all')][s]}位)、30〜34歳は <b>{man(a30)}</b>。全国平均より25〜29歳で <b>{'+' if diff>=0 else '−'}{man(abs(diff))}</b> です。",
            crumbs=[{"name": "都道府県別の年収", "url": "/pref/"}],
            og={"kicker": f"{p['name']}・25〜29歳の推計年収", "big": man(a25), "sub": f"47都道府県中 {rk[(2,'all')][s]}位(30〜34歳は{man(a30)})"},
            kpis=[{"label": "25〜29歳 推計年収", "value": man(a25), "sub": f"全国{rk[(2,'all')][s]}位"}, {"label": "30〜34歳 推計年収", "value": man(a30), "sub": f"全国{rk[(3,'all')][s]}位"}, {"label": "25〜29歳 月給(所定内)", "value": sen(d['all']['ages'][2]['計']['shoteinai']), "sub": "残業・賞与除く"}],
            tool_js="income", tool_preset={"age": 27, "gender": "all", "pref": s},
            sections=[{"h2": f"{p['name']}の年齢別 推計年収", "html": f"<table><thead><tr><th>年齢</th><th>男女計</th><th>男性</th><th>女性</th><th>全国(男女計)</th></tr></thead><tbody>{curve}</tbody></table>"},
                      {"h2": f"{p['name']}の企業規模別 推計年収(男女計)", "html": "<table><thead><tr><th>企業規模</th>" + "".join(f"<th>{l}</th>" for _, _, l, _ in BR) + f"</tr></thead><tbody>{sizes}</tbody></table><p>同じ{p['name']}でも、勤め先の企業規模で20代後半の年収は大きく変わります。転職で地域を変えずに年収を上げるなら、まず企業規模の差を確認してください。</p>"},
                      {"h2": f"{p['region']}の他の都府県との比較", "html": f"<table><thead><tr><th>都道府県</th><th>25〜29歳</th><th>30〜34歳</th><th>全国順位(25〜29歳)</th></tr></thead><tbody>{peer_rows}</tbody></table>"}],
            links=[{"name": f"{p['name']} {l}", "url": f"/pref/{s}/{b}/"} for _, b, l, _ in BR] + [{"name": q["name"], "url": f"/pref/{q['slug']}/"} for q in peers],
            sources=src(P), method_note=METHOD)))
        for ai, b, l, mid in BR:
            r = {g: d[g]["ages"][ai]["計"] for g in G}; n = {g: nat[g][ai] for g in G}
            best = max(SIZES, key=lambda z: (d["all"]["ages"][ai][z] or {}).get("annual") or 0)
            bshare = r["all"]["bonus"] / r["all"]["annual"] * 100
            gap = r["male"]["annual"] - r["female"]["annual"]
            size_rows = "".join(f"<tr><td>{sz}</td><td>{cell(d['all']['ages'][ai][sz])}</td><td>{cell(d['male']['ages'][ai][sz])}</td><td>{cell(d['female']['ages'][ai][sz])}</td><td>{cell(d['all']['ages'][ai][sz], 'kimatte')}</td><td>{cell(d['all']['ages'][ai][sz], 'bonus')}</td></tr>" for sz in SIZES)
            BOLD = ' style="font-weight:600"'
            peer_rows = "".join(f"<tr{BOLD if q['slug']==s else ''}><td><a href='/pref/{q['slug']}/{b}/'>{q['name']}</a></td><td>{man(q['data']['all']['ages'][ai]['計']['annual'])}</td><td>{man(q['data']['male']['ages'][ai]['計']['annual'])}</td><td>{man(q['data']['female']['ages'][ai]['計']['annual'])}</td></tr>" for q in [p] + peers)
            lead = (f"{p['name']}で働く{l}の推計年収は男女計 <b>{man(r['all']['annual'])}</b>(男性 {man(r['male']['annual'])}・女性 {man(r['female']['annual'])})。"
                    f"47都道府県中 <b>{rk[(ai,'all')][s]}位</b>、全国平均 {man(n['all']['annual'])} との差は <b>{'+' if r['all']['annual']>=n['all']['annual'] else '−'}{man(abs(r['all']['annual']-n['all']['annual']))}</b>。"
                    f"年収のうち賞与が占める割合は{bshare:.0f}%、男女差は{man(abs(gap))}です。")
            out.append(dict(path=f"/pref/{s}/{b}/", page=dict(title=f"{p['name']}の{l}の平均年収は{man(r['all']['annual'])}|男女別・企業規模別・全国{rk[(ai,'all')][s]}位", h1=f"{p['name']}の{l}の平均年収",
                description=f"{p['name']}の{l}({mid-2}〜{mid+2}歳)の推計年収は男女計{man(r['all']['annual'])}、男性{man(r['male']['annual'])}、女性{man(r['female']['annual'])}。月給・賞与・企業規模別の内訳と全国順位。",
                lead=lead, crumbs=[{"name": "都道府県別の年収", "url": "/pref/"}, {"name": p["name"], "url": f"/pref/{s}/"}],
                og={"kicker": f"{p['name']}・{l}の推計年収", "big": man(r['all']['annual']), "sub": f"男性{man(r['male']['annual'])}・女性{man(r['female']['annual'])}|全国{rk[(ai,'all')][s]}位"},
                kpis=[{"label": "推計年収(男女計)", "value": man(r['all']['annual']), "sub": f"全国{rk[(ai,'all')][s]}位"}, {"label": "男性", "value": man(r['male']['annual']), "sub": f"全国{rk[(ai,'male')][s]}位"}, {"label": "女性", "value": man(r['female']['annual']), "sub": f"全国{rk[(ai,'female')][s]}位"}, {"label": "月給(きまって支給)", "value": sen(r['all']['kimatte']), "sub": f"賞与 {man(r['all']['bonus'])}/年"}],
                tool_js="income", tool_preset={"age": mid, "gender": "all", "pref": s},
                sections=[{"h2": "月給と賞与の内訳", "html": breakdown(r, n)},
                          {"h2": f"企業規模別: {p['name']}の{l}", "html": f"<table><thead><tr><th>企業規模</th><th>男女計</th><th>男性</th><th>女性</th><th>月給</th><th>賞与</th></tr></thead><tbody>{size_rows}</tbody></table><p>{p['name']}の{l}で最も年収が高いのは <b>{best}</b> の企業です。同じ地域で転職先を選ぶときの目安になります。</p>"},
                          {"h2": f"{p['region']}の{l}の年収比較", "html": f"<table><thead><tr><th>都道府県</th><th>男女計</th><th>男性</th><th>女性</th></tr></thead><tbody>{peer_rows}</tbody></table>"}],
                links=[{"name": f"{p['name']} {l2}", "url": f"/pref/{s}/{b2}/"} for _, b2, l2, _ in BR if b2 != b] + [{"name": f"{q['name']} {l}", "url": f"/pref/{q['slug']}/{b}/"} for q in peers] + [{"name": f"{mid}歳の全国の年収", "url": f"/age/{mid}/"}],
                sources=src(P), method_note=METHOD)))
    return out

def job_pages(J, P, articles):
    out, nat = [], P["national"]["all"]
    jobs = [j for j in J["jobs"] if j["name"] != "不詳" and (j["total"]["計"] or {}).get("workers10", 0) >= 300 and (j["ages"][2]["計"] or {}).get("workers10", 0) >= MIN_W]
    rank25 = sorted(jobs, key=lambda j: -j["ages"][2]["計"]["annual"]); rk = {j["slug"]: i + 1 for i, j in enumerate(rank25)}
    okv = lambda r: round(r["annual"] / 10) if r and (r.get("workers10") or 0) >= MIN_W else None
    job_vs = [{"slug": j["slug"], "name": j["name"], "v": [okv(j["ages"][ai]["計"]) for ai, *_ in BR]} for j in sorted(jobs, key=lambda j: j["name"])]
    sw = next((j["slug"] for j in jobs if j["name"] == "ソフトウェア作成者"), jobs[0]["slug"]); kg = next((j["slug"] for j in jobs if j["name"] == "看護師"), jobs[1]["slug"])
    rows = "".join(f"<tr><td>{rk[j['slug']]}</td><td><a href='/job/{j['slug']}/'>{j['name']}</a><br><small class='muted'>{j.get('group','')}</small></td><td>{cell(j['ages'][1]['計'])}</td><td>{cell(j['ages'][2]['計'])}</td><td>{cell(j['ages'][3]['計'])}</td><td>{cell(j['ages'][4]['計'])}</td></tr>" for j in rank25)
    out.append(dict(path="/job/", page=dict(title=f"職種別 20代・30代の平均年収ランキング(全{len(jobs)}職種・{J['_meta']['year']}年)", h1="職種別 20代・30代の平均年収ランキング",
        description=f"25〜29歳の推計年収が最も高い職種は{rank25[0]['name']}({man(rank25[0]['ages'][2]['計']['annual'])})。厚労省の統計から{len(jobs)}職種の20〜39歳の年収を一覧。",
        lead=f"25〜29歳で推計年収が最も高いのは <b>{rank25[0]['name']}({man(rank25[0]['ages'][2]['計']['annual'])})</b>、2位は{rank25[1]['name']}、3位は{rank25[2]['name']}。全職種平均は{man(nat[2]['annual'])}です。",
        widget_html=vs_widget("job", job_vs, f"{sw},{kg}", [l for _, _, l, _ in BR]),
        og={"kicker": "職種別 25〜29歳の推計年収", "big": f"1位 {rank25[0]['name'][:10]}", "sub": f"{man(rank25[0]['ages'][2]['計']['annual'])}。全{len(jobs)}職種のランキング"},
        crumbs=[], sections=[{"h2": "職種別 推計年収(男女計・25〜29歳の順)", "html": f"<table><thead><tr><th>順位</th><th>職種</th><th>20〜24歳</th><th>25〜29歳</th><th>30〜34歳</th><th>35〜39歳</th></tr></thead><tbody>{rows}</tbody></table>"}],
        articles=[a for a in articles if a.get("category") == "job"][:8], links=[{"name": "都道府県別の年収ランキング", "url": "/pref/"}, {"name": "転職で年収が上がる確率", "url": "/tenshoku/up/"}],
        sources=src(J), method_note=METHOD + f" 労働者数が3,000人未満の職種、25〜29歳が300人未満の職種は除外。")))
    for j in jobs:
        s = j["slug"]; a25 = j["ages"][2]["計"]["annual"]; a30 = (j["ages"][3]["計"] or {}).get("annual")
        near = sorted((x for x in jobs if x is not j), key=lambda x: abs(x["ages"][2]["計"]["annual"] - a25))[:6]
        otc = lambda r: (f"{r['overtime']:.0f}時間" if r and (r.get('workers10') or 0) >= MIN_W and r.get('overtime') is not None else "—")
        curve = "".join(f"<tr><td>{J['_meta']['ages'][ai]}</td><td>{cell(j['ages'][ai]['計'])}</td><td>{cell(j['ages'][ai]['計'],'kimatte')}</td><td>{cell(j['ages'][ai]['計'],'bonus')}</td><td>{otc(j['ages'][ai]['計'])}</td><td>{man(nat[ai]['annual'])}</td></tr>" for ai in range(1, 9) if j["ages"][ai])
        sizes = "".join(f"<tr><td>{sz}</td>" + "".join(f"<td>{cell(j['ages'][ai][sz])}</td>" for ai in (2, 3, 4)) + "</tr>" for sz in SIZES)
        peak_ai = max((ai for ai in range(1, 10) if j["ages"][ai] and (j["ages"][ai]["計"] or {}).get("workers10", 0) >= MIN_W), key=lambda ai: j["ages"][ai]["計"]["annual"])
        out.append(dict(path=f"/job/{s}/", page=dict(title=f"{j['name']}の平均年収は? 20代・30代の年齢別・企業規模別({J['_meta']['year']}年)", h1=f"{j['name']}の年齢別 平均年収",
            description=f"{j['name']}の25〜29歳の推計年収は{man(a25)}(全{len(jobs)}職種中{rk[s]}位)。年齢別の月給・賞与、企業規模別の年収、近い年収の職種を厚労省の統計で一覧。",
            lead=f"{j['name']}の25〜29歳の推計年収は <b>{man(a25)}</b>(全{len(jobs)}職種中{rk[s]}位、全職種平均{man(nat[2]['annual'])})" + (f"、30〜34歳は <b>{man(a30)}</b>" if a30 else "") + f"。年収のピークは{J['_meta']['ages'][peak_ai]}の{man(j['ages'][peak_ai]['計']['annual'])}です。",
            crumbs=[{"name": "職種別の年収", "url": "/job/"}, {"name": j.get("group", "職種"), "url": "/job/"}],
            og={"kicker": f"{j['name'][:18]}・25〜29歳", "big": man(a25), "sub": f"{len(jobs)}職種中 {rk[s]}位|ピークは{J['_meta']['ages'][peak_ai]}の{man(j['ages'][peak_ai]['計']['annual'])}"},
            kpis=[{"label": "25〜29歳 推計年収", "value": man(a25), "sub": f"{len(jobs)}職種中{rk[s]}位"}, {"label": "30〜34歳 推計年収", "value": man(a30) if a30 else "—", "sub": "男女計"}, {"label": "ピーク", "value": man(j['ages'][peak_ai]['計']['annual']), "sub": J['_meta']['ages'][peak_ai]}],
            tool_js="income", tool_preset={"age": 27, "gender": "all", "job": s},
            sections=[{"h2": f"{j['name']}の年齢別 推計年収", "html": f"<table><thead><tr><th>年齢</th><th>推計年収</th><th>月給(残業代込み)</th><th>年間賞与</th><th>残業(月)</th><th>全職種平均</th></tr></thead><tbody>{curve}</tbody></table>"},
                      {"h2": "企業規模別の推計年収", "html": f"<table><thead><tr><th>企業規模</th><th>25〜29歳</th><th>30〜34歳</th><th>35〜39歳</th></tr></thead><tbody>{sizes}</tbody></table>"},
                      {"h2": "25〜29歳の年収が近い職種", "html": "<table><thead><tr><th>職種</th><th>25〜29歳</th><th>30〜34歳</th></tr></thead><tbody>" + "".join(f"<tr><td><a href='/job/{x['slug']}/'>{x['name']}</a></td><td>{man(x['ages'][2]['計']['annual'])}</td><td>{cell(x['ages'][3]['計'])}</td></tr>" for x in near) + "</tbody></table><p>年収水準が近い職種は、スキルの転用先の候補にもなります。</p>"}],
            links=[{"name": "職種別ランキング", "url": "/job/"}, {"name": "転職で年収が上がる確率", "url": "/tenshoku/up/"}, {"name": "企業規模別の月給", "url": "/tenshoku/scale/"}],
            sources=src(J), method_note=METHOD + " 職種別は男女計のみ。")))
    return out

def extra_pages(data, articles):
    P, J = data.get("estat_pref"), data.get("estat_job")
    out = []
    if P: out += pref_pages(P, articles)
    if P and J: out += job_pages(J, P, articles)
    return out
