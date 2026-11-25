"""静的サイトビルド: config + data + content → public/
使い方: python engine/build.py calc
"""
from __future__ import annotations
import json, re, shutil, sys, hashlib, datetime, email.utils
from urllib.parse import urlparse
from pathlib import Path
import markdown
from jinja2 import Environment, FileSystemLoader, select_autoescape
from common import ROOT, load_config, vertical_dir, load_articles, today

def rfc822(date_str: str) -> str:
    d = datetime.datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=datetime.timezone(datetime.timedelta(hours=9)))
    return email.utils.format_datetime(d)

ROOT_DIRS = "static|age|s|card|savings|zangyo|tenshoku|job|pref|articles|og"

def prefix_paths(out: Path, bp: str):
    """base_url がサブパス(例: user.github.io/repo)のとき、サイト内リンクを /repo/... に書き換える。
    独自ドメイン(パスなし)なら何もしない。guard はこの前に元のパスで検査済み。"""
    if not bp: return
    html_re = re.compile(r'((?:href|src|action)=")/(?!/)')
    js_re = re.compile(r"""(['"`(=])/(?=(?:%s)/)""" % ROOT_DIRS)
    for f in out.rglob("*"):
        if f.suffix == ".html":
            t = f.read_text(encoding="utf-8"); f.write_text(html_re.sub(lambda m: m.group(1) + bp + "/", t), encoding="utf-8")
        elif f.suffix == ".js":
            t = f.read_text(encoding="utf-8"); f.write_text(js_re.sub(lambda m: m.group(1) + bp + "/", t), encoding="utf-8")

def main(key: str):
    cfg = load_config(key)
    vd = vertical_dir(cfg)
    out = ROOT / "public" / key
    if out.exists():
        shutil.rmtree(out)
    (out / "static").mkdir(parents=True)
    data = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (vd / "data").glob("*.json") if p.stem not in ("tools", "topics", "source_state", "estat_state")}
    tools = json.loads((vd / "data" / "tools.json").read_text(encoding="utf-8"))
    meta = next((d["_meta"] for d in data.values() if isinstance(d, dict) and "sources" in d.get("_meta", {})), {"updated": today(), "sources": {}})
    cats = {c["key"]: c for c in cfg["categories"]}
    build_id = hashlib.md5(today().encode()).hexdigest()[:8]

    env = Environment(loader=FileSystemLoader(str(ROOT / "engine" / "templates")), autoescape=select_autoescape(["html", "xml"]))
    md = markdown.Markdown(extensions=["tables", "fenced_code", "toc"])

    articles = load_articles(cfg)
    tool_by_slug = {t["slug"]: t for t in tools}
    for a in articles:
        a["url"] = f"/{a['category']}/{a['slug']}/"
        a["category_name"] = cats.get(a["category"], {}).get("name", a["category"])
        md.reset(); a["html"] = md.convert(a["body"])
        a["rfc822"] = rfc822(a["date"])
        if a.get("tool") and a["tool"] in tool_by_slug:
            t = tool_by_slug[a["tool"]]
            a["tool_name"] = t["name"]; a["tool_url"] = f"/{t['category']}/{t['slug']}/"
        a["description"] = a.get("description") or a["body"].strip().split("\n")[0][:120]
        if isinstance(a.get("sources"), str):
            a["sources"] = json.loads(a["sources"])
    latest = articles

    base_ctx = dict(site=cfg, tools=tools, latest_articles=latest, data=data, meta=meta, build_id=build_id)
    urls = []

    def render(tpl: str, path: str, page: dict, **extra):
        p = out / path.strip("/") / "index.html" if path != "/" else out / "index.html"
        p.parent.mkdir(parents=True, exist_ok=True)
        page = dict(page, url=path)
        if page.get("og"):
            from ogimage import render_og
            name = (path.strip("/").replace("/", "_") or "home") + ".png"
            render_og(out / "og" / name, **page["og"]); page["og_image"] = f"{cfg['base_url']}/og/{name}"; page["og_file"] = name
        p.write_text(env.get_template(tpl).render(**base_ctx, page=page, **extra), encoding="utf-8")
        urls[:] = [u for u in urls if u["url"] != path]
        if not page.get("noindex"):
            urls.append(dict(url=path, lastmod=page.get("lastmod", today())))

    # home
    render("home.html", "/", dict(title=cfg["site_name"], description=cfg["description"], is_home=True,
        jsonld={"@context": "https://schema.org", "@type": "WebSite", "name": cfg["site_name"], "url": cfg["base_url"]}))
    # categories
    for c in cfg["categories"]:
        render("category.html", f"/{c['key']}/", dict(title=c["name"], description=c["description"]),
               category=c, cat_tools=[t for t in tools if t["category"] == c["key"]], cat_articles=[a for a in articles if a["category"] == c["key"]])
    # tools
    for t in tools:
        jsonld = [{"@context": "https://schema.org", "@type": "WebApplication", "name": t["name"], "url": f"{cfg['base_url']}/{t['category']}/{t['slug']}/",
                   "applicationCategory": cfg.get("app_category", "FinanceApplication"), "operatingSystem": "Web", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "JPY"}},
                  {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in t["faq"]]}]
        render("tool.html", f"/{t['category']}/{t['slug']}/", dict(title=t["title"], description=t["lead"], jsonld=jsonld, lastmod=meta["updated"]),
               tool=t, category=cats[t["category"]], related_articles=[a for a in articles if a["category"] == t["category"]])
    # articles
    for a in articles:
        jsonld = {"@context": "https://schema.org", "@type": "Article", "headline": a["title"], "datePublished": a["date"], "dateModified": a.get("updated", a["date"]),
                  "author": {"@type": "Organization", "name": cfg["author"]}, "publisher": {"@type": "Organization", "name": cfg["site_name"]}, "mainEntityOfPage": cfg["base_url"] + a["url"]}
        render("article.html", a["url"], dict(title=a["title"], description=a["description"], kind="article", jsonld=jsonld, lastmod=a.get("updated", a["date"])),
               article=a, related_articles=[x for x in articles if x["category"] == a["category"] and x["slug"] != a["slug"]])
    # vertical固有のデータページ (verticals/<key>/pages.py の extra_pages)
    pages_mod = vd / "pages.py"
    if pages_mod.exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location(f"{key}_pages", pages_mod); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        for pg in mod.extra_pages(cfg, data, tools, articles):
            render(pg.get("template", "datapage.html"), pg["path"], pg["page"], **pg.get("extra", {}))
    render("list.html", "/articles/", dict(title="解説記事一覧", description=f"{cfg['site_name']}の解説記事一覧"), items=articles)
    # 規約・運営者ページ: verticals/<key>/legal/*.md があればそれを使う(Jinjaで設定値を差し込んでから Markdown 化)
    legal_dir = vd / "legal"
    if legal_dir.exists():
        from common import parse_frontmatter
        op = cfg.get("operator", {}); unset = "<span class='todo'>【公開前に設定】</span>"
        operator_block = (f"- 運営者: {op.get('name') or unset}\n- 連絡先: {op.get('email') or unset}" + (f"\n- お問い合わせフォーム: <{op['form_url']}>" if op.get("form_url") else ""))
        contact_block = ((f"- **お問い合わせフォーム**: <{op['form_url']}>\n" if op.get("form_url") else "") + f"- **メール**: {op.get('email') or unset}")
        years = {k: v["_meta"].get("year") for k, v in data.items() if isinstance(v, dict) and "_meta" in v and v["_meta"].get("year")}
        data_years = "取り込んでいる調査年: " + "、".join(f"{v}年({k.replace('estat_', '賃金構造 ')})" for k, v in years.items()) if years else ""
        for f in sorted(legal_dir.glob("*.md")):
            meta_, body = parse_frontmatter(f.read_text(encoding="utf-8"))
            body = env.from_string(body).render(site=cfg, legal=cfg.get("legal", {"effective": today(), "updated": today()}), operator_block=operator_block, contact_block=contact_block, data_years=data_years)
            md.reset()
            render("static_page.html", f"/{f.stem}/", dict(title=meta_.get("title", f.stem), description=meta_.get("description", ""), html=md.convert(body), lastmod=cfg.get("legal", {}).get("updated", today())))
    else:
        for slug, title, body in [
            ("about", "運営者情報・免責事項", f"**{cfg['site_name']}**は、{cfg.get('about_blurb', '公的機関が公表する統計・制度の一次資料をもとに各種ツールと解説記事を提供するサイトです。')}\n\n計算結果はすべて概算です。重要な判断は必ず公式窓口や専門家にご確認ください。"),
            ("privacy", "プライバシーポリシー", "本サイトは第三者配信の広告サービス(Google AdSense)を利用しています。広告配信事業者は、ユーザーの興味に応じた広告を表示するためにCookieを使用することがあります。\n\nアクセス解析ツールとしてGoogle Analyticsを利用する場合があります。"),
        ]:
            md.reset()
            render("static_page.html", f"/{slug}/", dict(title=title, description=title, html=md.convert(body)))
    # sitemap / rss / robots / ads.txt
    (out / "sitemap.xml").write_text(env.get_template("sitemap.xml").render(site=cfg, urls=urls), encoding="utf-8")
    (out / "feed.xml").write_text(env.get_template("feed.xml").render(site=cfg, items=articles), encoding="utf-8")
    (out / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {cfg['base_url']}/sitemap.xml\n", encoding="utf-8")
    client = (cfg.get("adsense") or {}).get("client") or ""
    if client.startswith("ca-pub-") and "X" not in client:   # 本物のIDのときだけ ads.txt を出す
        (out / "ads.txt").write_text(f"google.com, {client.replace('ca-', '')}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    # static assets
    for f in (vd / "static").iterdir():
        shutil.copy(f, out / "static" / f.name)
    for f in (ROOT / "engine" / "static").iterdir():   # 共通UI(ヘッダー・メニュー等)
        shutil.copy(f, out / "static" / f.name)
    for name in data:
        if name.startswith("estat_"): continue   # 生データは大きいのでページ生成にだけ使う(ツールは model.json を読む)
        (out / "static" / f"{name}.json").write_text(json.dumps(data[name], ensure_ascii=False), encoding="utf-8")
    cards = data.get("cards")
    if cards:   # cards.json は年会費が変わるので、確認から半年たったら知らせる
        import datetime as _dt
        age = (_dt.date.today() - _dt.date.fromisoformat(cards["_meta"]["checked"])).days
        if age > 180: print(f"WARNING: cards.json の年会費は {age} 日前の確認です。公式サイトで確かめて checked を更新してください")
    from guard import check
    errs = check(cfg, out)
    if errs:
        print("GUARD FAILED:\n  " + "\n  ".join(errs[:30])); sys.exit(1)
    prefix_paths(out, urlparse(cfg["base_url"]).path.rstrip("/"))
    n_all = sum(1 for _ in out.rglob("index.html"))
    print(f"built {key}: {len(urls)} indexable / {n_all} total pages → {out} (guard OK)")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "calc")
