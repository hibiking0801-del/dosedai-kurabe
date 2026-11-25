# 自律更新・広告収益サイト エンジン

「自動更新される自律したモデル × Google AdSense」で回すための静的サイトエンジン。
複数バーティカル(ジャンル)を同じエンジンで走らせる前提で、`config/<key>.json` を切り替えるだけで別サイトをビルドできる。

```
site/
├── config/            # バーティカル設定 (calc = 本命, pachislot / exam = 雛形)
├── engine/
│   ├── sources.py     # 公的ソース監視 → 変更検知 → トピックキュー
│   ├── generate.py    # Claude で記事生成 (品質ゲート付き)
│   ├── calc_core.py   # 計算式のPython移植: 記事の数字はここで先に計算して渡す
│   ├── build.py       # Jinja2 で public/<key>/ に静的HTMLを生成
│   └── templates/
├── verticals/calc/
│   ├── data/rates.json   # 税率・料率(出典URL付き)。自動上書きしない
│   ├── data/tools.json   # ツール定義 + FAQ
│   ├── static/tools.js   # 手取り / 年金 / 住宅ローン / 退職金 の計算機
│   └── content/*.md      # 記事 (frontmatter付き Markdown)
└── .github/workflows/daily.yml  # 毎朝: 監視 → 生成 → ビルド → GitHub Pages デプロイ
```

## ローカルで動かす

```bash
pip install -r requirements.txt
python engine/sources.py calc            # 公式ページの更新検知 + トピック投入
python engine/generate.py calc --dry-run # APIを呼ばずにパイプラインを通す
python engine/generate.py calc           # 本番生成 (ANTHROPIC_API_KEY が必要)
python engine/build.py calc              # public/calc/ にビルド
python -m http.server -d public/calc 8080
```

## 本番運用の手順

1. `config/calc.json` の `base_url`、`adsense.client`(ca-pub-…)、`adsense.slots`、`analytics.ga4` を自分のものに差し替える。
2. GitHub リポジトリに push し、Settings → Pages → Source を **GitHub Actions** にする。
3. Secrets に `ANTHROPIC_API_KEY` を登録する。
4. `daily.yml` が毎朝 06:00 JST に走る。生成記事は `verticals/calc/content/` にコミットされるので、履歴で監査できる。
5. `verticals/calc/data/pending/` にファイルができたら公式ページが更新されたサイン。`rates.json` を手で確認・更新して `_meta.updated` を書き換える。

## 自律性と「やらないこと」の設計

- **数字はLLMに作らせない。** `calc_core.py` で計算した表だけを渡し、品質ゲートで「表にない金額」が多い記事は落とす。
- **料率は自動上書きしない。** 誤った税率でツールが動くのが最大のリスクなので、検知→人間承認→反映にする。
- **量産しない。** 1日2本が上限(`generation.articles_per_run`)。Google の「大量生成コンテンツの悪用」ポリシーは生成手段ではなく量と価値の有無で判定される。
- **出典は公的機関ドメインのみ**(`generate.py` の `ALLOWED_SOURCE_DOMAINS`)。
- 生成記事は frontmatter に `generated: true` と `model` を残す。

## 別バーティカルを走らせる

`config/pachislot.json` / `config/exam.json` は雛形。`verticals/<key>/{data,static,content}` を用意し、
`calc_core.example_table` 相当の「正しいデータ表」を作る関数をそのジャンル用に差し替える。

## 収益シミュレーション

`../simulation/` を参照。`simulate.py` が 9 ジャンル × 36 か月のモンテカルロ、`report.html` が結果。

## compare バーティカル(同世代くらべ) — 2026-11-16 追加

v2シミュレーションの勝者「欲 × 公開データ × 参入余地」の実装。ターゲットは22〜32歳の転職検討層。

- データ: `verticals/compare/data/stats.json`(国税庁 民間給与実態統計 第3表・第11表、厚労省 賃金構造基本統計調査 令和7年、雇用動向調査、JILPT D.I.、J-FLEC 2025)
- モデル: `engine/stats_core.py` → `data/model.json`(給与分布の対数正規フィット、1歳刻み補間、貯蓄の混合モデル)。stats.json を更新したら `python engine/stats_core.py` を再実行
- ページ生成: `verticals/compare/pages.py`(22〜39歳 × 男女計/男/女 = 54ページ、貯金2、転職4、ハブ3)
- 診断ツール: `static/tools.js`(年収上位何%、貯金上位何%、転職で上がる確率)
- J-FLEC のPDFはbot制限で未取得のため、貯蓄の年代別の一部が二次引用

### e-Stat 連携(2026-11-17 追加)

`engine/estat.py` が賃金構造基本統計調査(00450091)の公開Excelを e-Stat から取得する。**APIキーは不要**。

1. e-Stat の「ファイル」一覧を読み、表題で最新年の表を自動発見(都道府県別第1表 24ファイル、職種第5表 1ファイル)
2. statInfId と公開日を `data/estat_state.json` と比較し、変化があった時だけ再ダウンロード(生ファイルは `.cache/estat/`、git管理外)
3. `data/estat_pref.json`(47都道府県×年齢×性×企業規模)と `data/estat_job.json`(145職種×年齢×企業規模)に正規化
4. 調査年が変わったら `data/pending/` にメモ、topics に速報トピックを先頭で積む
5. `stats_core.py` が全国比の補正係数を `model.json` に追加 → 診断ツールで都道府県・職種を選べる

推計年収 = きまって支給する現金給与額 × 12 + 年間賞与。全国値は47都道府県の労働者数加重平均で、厚労省概況の公表値と一致することを確認済み。
300人未満のセルは「標本少」表示、労働者3,000人未満の職種はページを作らない。

生成ページ: `/pref/`(ランキング)、`/pref/{県}/`(47)、`/pref/{県}/{20-24|25-29|30-34|35-39}/`(188)、`/job/`(ランキング)、`/job/{職種}/`(140)

```bash
python engine/estat.py compare && python engine/stats_core.py && python engine/build.py compare && python -m http.server -d public/compare 8766
```

### 結果演出・シェア・対決(2026-11-17 追加)

- 診断は「照合中 → 順位カウントダウン → 層別メッセージ → シェア」の順に明かす。上位層は結果カードでシェア、中央値未満は中央値の事実と転職の次の一手を出す
- シェアURL `/s/i/{年齢}/{性別}/{バケット}/` と `/s/s/{年代}/{世帯}/{バケット}/` は noindex・広告なしの受け皿で、OGP画像付き(704ページ)。友だちがその場で診断できる
- `/pref/` と `/job/` に1対1の年収対決ウィジェット。`#vs=tokyo,osaka&br=1&g=female` で状態を共有
- OGP画像は `engine/ogimage.py`(Pillow)。`.cache/og/` に再利用キャッシュ。CIでは `fonts-noto-cjk` を入れる
- 倫理と収益を守るルールは [GUARDRAILS.md](GUARDRAILS.md)。`engine/guard.py` がビルドの最後に検査し、違反があればビルドを失敗させる

### UIの作り直し(2026-11-17)

参考サイトのUIの型(固定ヘッダー+細線ハンバーガー、全画面メニュー、英字の細い大見出し+日本語見出し、線画アイコンの枠線カード、矢印型ステップ、上へ戻るボタン)を取り入れた。ブランド要素は使っていない。

- 共通UIシェル: `engine/static/ui.css` / `engine/static/ui.js` / `engine/templates/icons.html`(全バーティカル共通)
- メニュー構成は `config/<key>.json` の `menu`、ヘッダーのボタンは `header_cta`
- トップ: `engine/templates/home_compare.html`。ヒーローの10秒診断フォームは年収を URL に載せず sessionStorage で年齢ページへ渡し、到着と同時に結果を明かす
- 共有カード(画像)は廃止。シェアは X・LINE・リンクコピーの1行のみ

### 見出しの切替・月収入力・職種の2段階選択・残業・ステータス画像(2026-11-17)

- トップの大見出しは `config/compare.json` の `hero_variants`(5案)を訪問者ごとにランダムで1つ固定表示。`?hv=avg` のように指定すると確認できる。GA4 では `hero_view` と、`reveal`・`quick_submit` イベントの `hero` パラメータで案ごとの診断開始率を比べる
- 年収/月収の切替。月収のときは「月収×12+ボーナス◯か月分」で換算し、ボーナス不明なら同年代の全国平均(賃金構造基本統計調査の賞与÷月給)を使う
- 職種は「ジャンル(15)→職種」の2段階。ジャンルは日本標準職業分類の並び順で `engine/estat.py` の `JOB_GROUPS` が付ける。都道府県は地方ごとのグループ
- 残業時間: 産業別第1表の超過実労働時間数(6月分)を取り込み、`/zangyo/`(業種・職種ランキング、時給換算)と `/zangyo/{業種}/`(16業種)を生成。残業診断は平均との比較のみ(分布は非公表のため順位は出さない)。月45時間・80時間を超えると上限規制と相談窓口を案内する
- 結果は「同い年100人中 上から◯番目」で表示。ステータス画像(1080×1350)を端末内で作って保存できる。金額は本人がチェックしたときだけ画像に入る

### UIパターンとポリシー(2026-11-17)

- トップ: H1は検索向けのキーワード文で固定(`年齢別の平均年収・中央値を同世代と比較|年収・貯金・残業の上位何%診断`)。入れ替わるキャッチコピーは見出しタグの外。3ステップは入力フォームの直上。「このサイトでわかること」で重要キーワードのページへ固定リンク。FAQPage の構造化データ
- UIパターン(`engine/static/ui.js` / `ui.css`): スケルトン(データ読み込み中)、トースト(コピー・保存・削除の取り消し)、ボトムシート(ステータス画像。スマホは下からせり上がり、下スワイプで閉じる)、オートコンプリート(職種をキーワード・言い換えで検索)、スワイプで消せる診断履歴(端末内・順位のみ)、キャッチコピーの文字アニメ、分布図の伸び・数字のカウントアップ、ボタンの波紋。すべて「視差効果を減らす」設定で止まる
- 引っ張って更新はブラウザ標準の動作とぶつかるため実装していない
- 規約: `verticals/compare/legal/*.md`(プライバシーポリシー・運営者情報/免責・広告について・データの出典と計算方法・お問い合わせ)。設定値を差し込んでページ化
- 公開前の手順は [docs/launch.md](docs/launch.md)。AdSense を有効にすると、運営者情報が空なら `guard.py` がビルドを止める

### クレジットカード枠(2026-11-24)

- 年収診断で**上位30%以内**の結果にだけ「上位層のカード選び」を出し、`/card/`(年会費の比較と、年会費が利用額の何%かの計算)へつなぐ。中央値付近・未満には出さない
- 年会費は公式サイトで確認した値だけを `verticals/compare/data/cards.json` に確認日つきで置く(半年でビルドが警告)。ASPで承認されたリンクは各カードの `aff_url` に入れると、PR表示・rel="sponsored" で出る
- `guard.py`: カードの設定に `audience: top30` がない、判定が30%より緩い、判定の外にカード広告がある、中央値未満の分岐で呼んでいる、のどれかでビルド失敗
