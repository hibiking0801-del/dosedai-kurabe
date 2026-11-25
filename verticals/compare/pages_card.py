"""/card/ ゴールド・プラチナカードの年会費比較(PRを含むページ)
- 年会費は公式サイトで確認した値だけを載せる(確認日つき)
- 自分の利用額で『年会費は利用額の何%か』を計算するツール(data-tool=card)
- アフィリエイトのリンクがあれば PR 表示・rel="sponsored" で出す。なければ公式サイトへの通常リンク
"""
from __future__ import annotations
import html

def card_pages(C):
    if not C: return []
    cards = sorted(C["cards"], key=lambda c: c["fee_year"])
    def link(c):
        if c.get("aff_url"):
            return f'<span class="pr-label">PR</span><a data-aff="credit_card" href="{html.escape(c["aff_url"])}" rel="sponsored noopener" target="_blank">公式サイトで詳しく見る</a>'
        return f'<a href="{html.escape(c["official_url"])}" rel="noopener" target="_blank">公式サイト</a>'
    rows = "".join(f"<tr><td><b>{c['name']}</b><br><small class='muted'>{c['issuer']}・{c['tier']}</small></td><td><b>{c['fee_year']:,}円</b>{'<br><small>' + c['fee_note'] + '</small>' if c.get('fee_note') else ''}</td><td><small>{c['family']}</small></td><td>{link(c)}</td></tr>" for c in cards)
    pr = '<p class="pr-note"><span class="pr-label">PR</span>このページには広告(アフィリエイトリンク)を含む場合があります。掲載順は年会費の安い順で、報酬の有無で順位を変えていません。</p>'
    return [dict(path="/card/", page=dict(
        title="ゴールド・プラチナカードの年会費比較|年会費は利用額の何%?(アメックス・JCB・三井住友)",
        h1="年会費で比べる、ゴールド・プラチナカード",
        description="アメックスのグリーン・ゴールド・プリファード・プラチナ、JCBゴールド、三井住友カード ゴールド(NL)の年会費を公式情報で比較。毎月の利用額を入れると、年会費が利用額の何%に当たるかを計算します。",
        lead="年会費のかかるカードは、<b>年間にどれだけ使うか</b>と<b>特典を使い切れるか</b>で元が取れるかが決まります。まず、自分の利用額だと年会費が何%に当たるかを確かめましょう。",
        widget_html=pr, crumbs=[], tool_js="card",
        sections=[{"h2": "年会費の比較(年会費の安い順)", "html": f"<table><thead><tr><th>カード</th><th>年会費(税込)</th><th>家族カード</th><th></th></tr></thead><tbody>{rows}</tbody></table><p class='muted small'>各社公式サイトで{C['_meta']['checked']}に確認した年会費です。入会特典やポイント還元は時期で変わるため、申し込み前に公式サイトで確認してください。</p>"},
                  {"h2": "申し込む前に知っておきたいこと", "html": "<ul><li><b>審査は発行会社が決めます。</b>年収だけで決まるものではなく、当サイトの診断結果は審査の通りやすさを示すものではありません。</li><li><b>リボ払い・分割払いには手数料(金利)がかかります。</b>年会費より大きな負担になることがあるので、支払いは一括払いを基本にしましょう。</li><li><b>キャッシングは借入れです。</b>カードを持つことと、お金を借りることは別に考えましょう。</li><li><b>特典を使い切れるかが分かれ目です。</b>空港ラウンジ、旅行保険、ホテル特典などを使わないなら、年会費の安いカードで十分なことも多くあります。</li></ul>"}],
        faq=[{"q": "ゴールドカードは年収いくらから持てる?", "a": "発行会社は申し込みの条件として年収の基準を公表していないことが多く、審査は年収以外の要素も含めて行われます。年収だけで判断せず、公式サイトの申込条件を確認してください。"},
             {"q": "年会費の元を取るには?", "a": "年会費÷年間の利用額で、利用額に対する負担の割合が分かります。この割合を、ポイントや特典で受け取れる価値が上回るかどうかが目安です。"}],
        links=[{"name": "年収 上位何%診断", "url": "/age/income/"}, {"name": "広告・アフィリエイトについて", "url": "/ads/"}],
        sources=[{"name": c["issuer"] + " 公式サイト(" + c["name"] + ")", "url": c["official_url"]} for c in cards],
        method_note=f"年会費は{C['_meta']['checked']}時点の公式サイトの表示(税込)。")) ]
