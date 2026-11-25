# 公開前チェックリスト(AdSense・GA4・ポリシー)

`config/compare.json` に値を入れて `python engine/build.py compare` を通せば、タグ・ads.txt・確認用メタタグは自動で入る。
ガード(`engine/guard.py`)が、運営者情報の空欄や ID の書式ミスを見つけるとビルドを止める。

## 0. あなたが用意するもの

| 項目 | 設定場所 | 例 |
|---|---|---|
| 運営者名(個人名・屋号・法人名) | `operator.name` | 同世代くらべ編集部(運営: 〇〇) |
| 連絡先メール または お問い合わせフォームURL | `operator.email` / `operator.form_url` | contact@your-domain.jp / Googleフォーム |
| 独自ドメイン | `base_url` | https://dosedai.jp |
| AdSense パブリッシャーID | `adsense.client` | ca-pub-1234567890123456 |
| GA4 測定ID | `analytics.ga4` | G-XXXXXXXXXX |
| Search Console 確認コード | `search_console.verification` | (HTMLタグの content の値) |

## 1. ドメインと公開

1. 独自ドメインを取得し、GitHub Pages(または Cloudflare Pages)に向ける
2. `base_url` を本番URLにしてビルド → 公開
3. Search Console にプロパティを追加 → HTMLタグの値を `search_console.verification` に入れて再公開 → 所有権を確認 → `sitemap.xml` を送信

## 2. GA4

1. Google アナリティクスで「プロパティ」→「ウェブ」データストリームを作成し、測定ID(G-…)を `analytics.ga4` に入れる
2. 「キーイベント」に `quick_submit`(トップから診断を始めた)と `reveal`(結果を見た)を登録
3. カスタムディメンションに、イベントパラメータ `hero`(見出し案)、`tool`、`bucket`、`mode` を登録 → 見出し案ごとの診断開始率を比べられる
4. データ保持期間を14か月に変更(初期値は2か月)

| イベント | いつ | パラメータ(金額は含めない) |
|---|---|---|
| hero_view | トップの見出しが表示された | hero |
| quick_submit | トップのフォームから診断を始めた | hero, mode(年収/月収) |
| reveal | 診断結果を明かした | tool, bucket(上位◯%以内の帯), hero |
| share | シェアリンクを押した | method, kind |
| status_image | ステータス画像を作った | kind, amount(金額を入れたか 0/1) |
| vs | 対決を表示した | kind |

## 3. AdSense

1. AdSense に申し込み、サイトに独自ドメインを登録する(サブドメインや github.io では審査に通りにくい)
2. パブリッシャーID(ca-pub-…)を `adsense.client` に入れて再公開 → `google-adsense-account` メタタグと `ads.txt` が自動で入る → AdSense 管理画面でサイトの所有権を確認
3. 審査を待つ(数日〜数週間)。審査中もページは公開したままにする
4. 承認後、「広告」→「サイト別」で自動広告をオン。手動広告ユニットを作った場合は `adsense.slots` にIDを入れる
5. 「プライバシーとメッセージ」→「欧州の規制」で Google 認定の同意管理(CMP)メッセージを作成・公開する(EEA・英国・スイスからの閲覧で必要)。サイト側は同意前は denied で始める設定済み
6. 「ブロックのコントロール」→「すべてのサイト」→「広告主のカテゴリ」と「センシティブなカテゴリ」で、消費者金融・ギャンブルなど、`/ads/` で掲載しないと宣言した分野をブロックする(サイトのルールと AdSense 側をそろえる)
7. 「アカウント」→「設定」→ GA4 とリンクすると、ページごとの広告収益を GA4 で見られる

### 審査で見られる点(準備済み)

- [x] プライバシーポリシー(Cookie・パーソナライズ広告・オプトアウト方法・外部送信の公表事項)
- [x] 運営者情報・免責事項、お問い合わせ窓口 ← **運営者名と連絡先の入力が必要**
- [x] 独自コンテンツ(公的統計からの計算ページ 470枚+解説記事)。工事中のページなし
- [x] 誤クリックを誘う配置をしない(ガードで検査)
- [x] ナビゲーション(固定ヘッダー・メニュー・パンくず)

## 4. 法令まわり(対応済み)

- **電気通信事業法の外部送信規律**: プライバシーポリシー第6項に、送信先・送信される情報・目的・拒否の方法を公表
- **景品表示法のステマ規制**: アフィリエイトに「PR」表示、`/ads/` に方針を掲載
- **個人情報保護法**: 取得する情報と目的、第三者提供、開示請求の窓口を記載。診断の入力値は端末外に送信しない設計

## 5. アフィリエイト(ASP)

- 公開して流入が付いてから申し込む。クレジットカードや転職の案件は、ASPと広告主の審査がある
- 主なASP: A8.net(https://www.a8.net/)、バリューコマース(https://www.valuecommerce.ne.jp/)、afb(https://www.afi-b.com/)、もしもアフィリエイト(https://af.moshimo.com/)
- 承認されたリンクは、転職は `config/compare.json` の `affiliates.career`、カードは `verticals/compare/data/cards.json` の各カードの `aff_url` に入れる
- 報酬額や条件は案件ページで確認する。広告主の規約(比較・ランキング表現の禁止事項など)も必ず読む
