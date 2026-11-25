"""残業時間のページ群(厚労省 賃金構造基本統計調査・超過実労働時間数)
- /zangyo/          業種別ランキング + 残業診断 + 時給換算 + 職種別の残業
- /zangyo/{業種}/    年齢別・男女別の残業時間と時給換算
"""
from __future__ import annotations
BR = [(1, "20〜24歳"), (2, "25〜29歳"), (3, "30〜34歳"), (4, "35〜39歳")]
G = {"all": "男女計", "male": "男性", "female": "女性"}
MIN_W = 30

def ok(r): return r and (r.get("workers10") or 0) >= MIN_W and r.get("overtime") is not None
def hourly(r): return r["kimatte"] * 1000 / (r["hours"] + r["overtime"])
def hcell(r, f, unit=""):
    return f"{f(r)}{unit}" if ok(r) else "<span class='muted'>人数少</span>"

def src(I):
    return [{"name": f"厚生労働省 賃金構造基本統計調査({I['_meta']['year']}年) 産業別・職種別(e-Stat)", "url": I["_meta"]["url"]}]

NOTE = "残業時間は6月分の超過実労働時間数(休日出勤を含む、月あたり)。一般労働者(短時間労働者を除く)の平均で、残業がない人も含みます。時給換算=きまって支給する現金給与額÷(所定内実労働時間+超過実労働時間)。"

def zangyo_pages(I, J, articles):
    inds = [x for x in I["industries"] if x["slug"] != "all"]; nat = next(x for x in I["industries"] if x["slug"] == "all")
    rec = lambda x, g="all", ai=2: x["data"][g]["学歴計"]["ages"][ai]
    rk = sorted(inds, key=lambda x: -(rec(x)["overtime"] or 0))
    rows = "".join(f"<tr><td>{i+1}</td><td><a href='/zangyo/{x['slug']}/'>{x['name']}</a></td><td><b>{rec(x)['overtime']:.0f}時間</b></td><td>{rec(x)['annual']/10:,.0f}万円</td><td>{hourly(rec(x)):,.0f}円</td></tr>" for i, x in enumerate(rk))
    by_h = sorted(inds, key=lambda x: hourly(rec(x)))
    hrows = "".join(f"<tr><td><a href='/zangyo/{x['slug']}/'>{x['name']}</a></td><td>{hourly(rec(x)):,.0f}円</td><td>{rec(x)['overtime']:.0f}時間</td></tr>" for x in by_h)
    curve = "".join(f"<tr><td>{I['_meta']['ages'][ai]}</td>" + "".join(f"<td>{hcell(rec(nat, g, ai), lambda r: format(r['overtime'], '.0f'), '時間')}</td>" for g in G) + "</tr>" for ai in range(1, 9))
    out = []
    jobs_ot = []
    if J:
        for j in J["jobs"]:
            r = j["ages"][2] and j["ages"][2]["計"]
            if j["name"] != "不詳" and ok(r) and (j["total"]["計"] or {}).get("workers10", 0) >= 300: jobs_ot.append((j, r))
        jobs_ot.sort(key=lambda t: -t[1]["overtime"])
    jtop = "".join(f"<tr><td><a href='/job/{j['slug']}/'>{j['name']}</a></td><td>{r['overtime']:.0f}時間</td><td>{r['annual']/10:,.0f}万円</td></tr>" for j, r in jobs_ot[:15])
    jlow = "".join(f"<tr><td><a href='/job/{j['slug']}/'>{j['name']}</a></td><td>{r['overtime']:.0f}時間</td><td>{r['annual']/10:,.0f}万円</td></tr>" for j, r in jobs_ot[-10:][::-1])
    top, low = rk[0], rk[-1]
    out.append(dict(path="/zangyo/", page=dict(title=f"残業が多い業種・少ない業種ランキング|20代の残業時間と時給換算({I['_meta']['year']}年)", h1="残業時間、同業・同世代とくらべてどう?",
        description=f"25〜29歳の残業(月)は{top['name']}が{rec(top)['overtime']:.0f}時間で最多、{low['name']}が{rec(low)['overtime']:.0f}時間で最少。業種別・職種別の残業時間と時給換算を厚労省の統計で一覧。自分の残業を同業の同世代と比べる診断つき。",
        lead=f"25〜29歳の月の残業時間は、全業種平均で<b>{rec(nat)['overtime']:.0f}時間</b>。最も多い{top['name']}は<b>{rec(top)['overtime']:.0f}時間</b>、最も少ない{low['name']}は<b>{rec(low)['overtime']:.0f}時間</b>と、業種で{rec(top)['overtime']/max(1, rec(low)['overtime']):.1f}倍の差があります。",
        crumbs=[], kpis=[{"label": "全業種の平均(25〜29歳)", "value": f"{rec(nat)['overtime']:.0f}時間", "sub": "月あたり"}, {"label": "最も多い業種", "value": f"{rec(top)['overtime']:.0f}時間", "sub": top["name"]}, {"label": "最も少ない業種", "value": f"{rec(low)['overtime']:.0f}時間", "sub": low["name"]}],
        tool_js="zangyo", tool_preset={"age": 27},
        og={"kicker": "25〜29歳の月の残業時間", "big": f"最多 {rec(top)['overtime']:.0f}時間", "sub": f"{top['name']}。最少は{low['name']}の{rec(low)['overtime']:.0f}時間"},
        sections=[{"h2": "業種別 残業時間ランキング(25〜29歳・男女計)", "html": f"<table><thead><tr><th>順位</th><th>業種</th><th>残業(月)</th><th>推計年収</th><th>時給換算</th></tr></thead><tbody>{rows}</tbody></table>"},
                  {"h2": "残業込みで見た『時給』が低い業種", "html": f"<p>月給が高くても、残業が多ければ時給は下がります。25〜29歳の時給換算が低い順です。</p><table><thead><tr><th>業種</th><th>時給換算</th><th>残業(月)</th></tr></thead><tbody>{hrows}</tbody></table>"},
                  {"h2": "残業が多い職種 TOP15(25〜29歳)", "html": f"<table><thead><tr><th>職種</th><th>残業(月)</th><th>推計年収</th></tr></thead><tbody>{jtop}</tbody></table>"},
                  {"h2": "残業が少ない職種(25〜29歳)", "html": f"<table><thead><tr><th>職種</th><th>残業(月)</th><th>推計年収</th></tr></thead><tbody>{jlow}</tbody></table>"},
                  {"h2": "年齢別の残業時間(全業種)", "html": f"<table><thead><tr><th>年齢</th><th>男女計</th><th>男性</th><th>女性</th></tr></thead><tbody>{curve}</tbody></table>"}],
        faq=[{"q": "残業の上限は何時間?", "a": "労働基準法の時間外労働の上限は、原則として月45時間・年360時間です。特別な事情がある場合でも、年720時間、複数月平均80時間以内(休日労働を含む)、単月100時間未満(休日労働を含む)が限度です。"},
             {"q": "この残業時間はサービス残業を含む?", "a": "統計は事業所が把握している実労働時間です。記録に残らない残業は含まれないため、実態はこれより多い可能性があります。"}],
        links=[{"name": f"{x['name']}の残業", "url": f"/zangyo/{x['slug']}/"} for x in rk[:8]], links_title="業種別に見る",
        sources=src(I), method_note=NOTE)))
    for x in inds:
        r = rec(x); n = rec(nat)
        tab = "".join(f"<tr><td>{I['_meta']['ages'][ai]}</td>" + "".join(f"<td>{hcell(rec(x, g, ai), lambda q: format(q['overtime'], '.0f'), '時間')}</td>" for g in G) + f"<td>{hcell(rec(x, 'all', ai), lambda q: format(hourly(q), ',.0f'), '円')}</td><td>{hcell(rec(nat, 'all', ai), lambda q: format(q['overtime'], '.0f'), '時間')}</td></tr>" for ai in range(1, 9))
        uni = x["data"]["all"].get("大学", {}).get("ages", [None] * 12)
        uni_rows = "".join(f"<tr><td>{I['_meta']['ages'][ai]}</td><td>{hcell(uni[ai], lambda q: format(q['overtime'], '.0f'), '時間')}</td><td>{hcell(uni[ai], lambda q: format(q['annual']/10, ',.0f'), '万円')}</td><td>{hcell(uni[ai], lambda q: format(hourly(q), ',.0f'), '円')}</td></tr>" for ai in range(1, 6))
        pos = rk.index(x) + 1
        out.append(dict(path=f"/zangyo/{x['slug']}/", page=dict(title=f"{x['name']}の残業時間は月何時間? 20代・30代の年齢別・男女別と時給換算", h1=f"{x['name']}の残業時間",
            description=f"{x['name']}で働く25〜29歳の残業は月{r['overtime']:.0f}時間(全業種平均{n['overtime']:.0f}時間・{len(inds)}業種中{pos}番目に多い)。年齢別・男女別の残業時間、時給換算、大卒の水準を厚労省の統計で一覧。",
            lead=f"{x['name']}で働く25〜29歳の残業は月<b>{r['overtime']:.0f}時間</b>。全業種平均({n['overtime']:.0f}時間)より{'多く' if r['overtime'] > n['overtime'] else '少なく'}、{len(inds)}業種中<b>{pos}番目</b>に多い業種です。時給に直すと<b>{hourly(r):,.0f}円</b>(全業種{hourly(n):,.0f}円)。",
            crumbs=[{"name": "残業時間", "url": "/zangyo/"}],
            kpis=[{"label": "残業(25〜29歳)", "value": f"{r['overtime']:.0f}時間", "sub": f"{len(inds)}業種中{pos}番目に多い"}, {"label": "時給換算", "value": f"{hourly(r):,.0f}円", "sub": "残業込み"}, {"label": "推計年収", "value": f"{r['annual']/10:,.0f}万円", "sub": "25〜29歳"}],
            tool_js="zangyo", tool_preset={"age": 27, "ind": x["slug"]},
            og={"kicker": f"{x['name']}・25〜29歳の残業", "big": f"月{r['overtime']:.0f}時間", "sub": f"全業種平均{n['overtime']:.0f}時間|時給換算{hourly(r):,.0f}円"},
            sections=[{"h2": f"{x['name']}の年齢別 残業時間", "html": f"<table><thead><tr><th>年齢</th><th>男女計</th><th>男性</th><th>女性</th><th>時給換算</th><th>全業種</th></tr></thead><tbody>{tab}</tbody></table>"},
                      {"h2": f"大卒で{x['name']}に勤める人", "html": f"<table><thead><tr><th>年齢</th><th>残業(月)</th><th>推計年収</th><th>時給換算</th></tr></thead><tbody>{uni_rows}</tbody></table>"}],
            links=[{"name": "業種別の残業ランキング", "url": "/zangyo/"}] + [{"name": f"{y['name']}の残業", "url": f"/zangyo/{y['slug']}/"} for y in rk if y is not x][:8],
            sources=src(I), method_note=NOTE)))
    return out
