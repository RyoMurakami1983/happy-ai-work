# happy-ai-work

> 仕事・学習・ライティング・コーディングを継続的に改善する Codex 用 skills／plugins／workspace template の母艦。

CodexデスクトップアプリとCodex CLIで再利用するワークフローを、標準導入のplugin、用途別の任意plugin、試用用pluginとして管理します。

## Constitution

公式`happy-ai-work`の開発・評価・配布判断は[CONSTITUTION.md](CONSTITUTION.md)を正本とし、日常判断では[Constitution Summary](docs/CONSTITUTION_SUMMARY.md)を入口にします。個人philosophy、repo固有Mission、public利用先のdownstream Constitutionを分離し、村上さん固有の価値観をplugin利用先へ暗黙適用しません。

公開評価case、private eval、sealed hold-out、sanitize済み履歴の境界は[Evaluation assets](docs/EVALUATION_ASSETS.md)を参照してください。

## Plugins

| plugin | 用途 |
| --- | --- |
| `happy-core` | 判断軸とhome初期化、意思決定、目的と道、先の先と後の先、違和感と想い、余白、極めと残心、短歌と俳句 |
| `happy-coding` | インタビュー、PRD、設計、実装、言語／framework支援、デバッグ、評価、レビュー、CI対応 |
| `happy-docs` | 利用者向けの操作手引きや変更案内、ホームビデオ（任意導入） |
| `happy-improvement` | スキル開発者向けの強化と改善（任意導入、標準導入に含めない） |
| `happy-preview` | 正式採用前のskillsを任意導入して試用（実利用検証中） |

## 導入

標準導入は Codex CLI、Git、[uv](https://docs.astral.sh/uv/) が使える端末で次のコマンドを実行します。事前のcloneは不要です。[導入スクリプト](scripts/install.py) はGitHubのmarketplaceを登録し、`happy-core` と `happy-coding` を導入します。両方の導入に成功したら、Codexのユーザー設定に `skills.catalog_layout = "legacy"` を自動で追加します。新しいチャットでは、プラグインごとに名前を省略する形式から、スキル名を個別に並べる形式に変わります。他のプラグインにも適用されます。

```powershell
uv run --script https://raw.githubusercontent.com/RyoMurakami1983/happy-ai-work/main/scripts/install.py
```

末尾に `--dry-run` を付けると、書き込まずに導入内容と設定先を確認できます。clone済みのローカル版を使う場合はrepoルートで `uv run --script scripts/install.py --local` を実行します。

設定先は `CODEX_HOME`（未指定なら `~/.codex`）の `config.toml` です。既存のファイルは変更前に同じフォルダの `config.toml.*.bak` に保存し、指定済みの表示形式は維持します。表示だけ元に戻すには追加した `catalog_layout` 行を削除します。プラグインの登録も戻るため、設定ファイル全体の復元には注意してください。

Codexアプリのプラグイン画面や `codex plugin add` で個別に入れた場合は、このスクリプトは実行されません。アプリから `happy-core` を追加した後は、新しいチャットで「Happy AI Workのホーム初期設定をしてください」と依頼できます。Home BootstrapがAGENTS.mdとスキル一覧の設定をまとめて確認し、承認後に適用します。表示だけを設定する場合は上記コマンドに `--catalog-only` を付けると再インストールせずに表示を設定できます。導入後は新規チャットで確認してください。

plugin配下を変更したPRでは、CIが対象pluginのversion増加を自動検査します。repo直下READMEやdocsだけの変更は対象外です。

更新時は[plugin更新の確認手順](docs/plugin-update-verification.md)で、配布commit・version・導入済み内容・新しい会話での読込を別々に確認します。

## 主要skills

### happy-core

| 判断軸 | 見るもの |
| --- | --- |
| [目的と道](plugins/happy-core/skills/choose-path-to-goal/SKILL.md) | 到達したい状態から、限られた力で届く道を選び直せているか |
| [先の先と後の先](plugins/happy-core/skills/sequence-handoffs-and-dependencies/SKILL.md) | 相手に価値が届くまでの流れを見て、今すり合わせること・進めること・待つことを選べているか |
| [問いと見極め](plugins/happy-core/skills/identify-decision-critical-unknowns/SKILL.md) | 何を確かめれば選べるか、十分に分かっているか |
| [違和感と想い](plugins/happy-core/skills/understand-intent-behind-concerns/SKILL.md) | 自他の望みや引っかかりを見落としていないか |
| [余白](plugins/happy-core/skills/preserve-room-to-think-and-change/SKILL.md) | 必要十分なものを保ち、次に考え・選び・変える余地があるか |
| [極めと残心](plugins/happy-core/skills/verify-completion-and-recover-from-failure/SKILL.md) | 必要な時機に結果が届き、その後を確かめ立て直せるか |
| [短歌と俳句](plugins/happy-core/skills/refine-without-losing-meaning/SKILL.md) | 核と関係が、意味を薄めない形で届くか |

[Home Bootstrap](plugins/happy-core/skills/configure-codex-home-agents-and-hooks/SKILL.md)は、共通方針をhomeへ安全に届ける導入機能です。home設定は別途明示承認の対象です。

各判断軸の本文を正本とし、この一覧は選ぶための見取り図です。全軸を毎回使う順序表ではありません。実務で必要な軸を読み、観察できる過程と結果に照らして使います。コア同士の一律の優先順位は設けず、依頼の目的・制約に照らし、所有者の判断が必要な衝突は確認します。coreはpreview対象外ですが、採用と実利用での効果実証は別です。

旧previewの短歌と俳句・余白・極めと残心を利用していた場合はcoreとpreviewを更新し、明示呼出しを`happy-core`の[新しいID](#happy-coreのid移行)へ変更してください。古い登録が残れば旧skillのみ無効化・削除し、他のpreview skillまで削除しないでください。短歌と俳句の[過去の移行と検証範囲](docs/design/018_SKILL_COMPRESSION_AND_TANKA_MIGRATION.md)は当時の記録です。

### happy-coding

- [non-disruptive-gui-testing](plugins/happy-coding/skills/non-disruptive-gui-testing/SKILL.md) は、利用者が作業を続けられる非表示テストと、実画面で確認する操作を切り分けます。

- `github-issue`: 現repoの後続作業を実行可能なGitHub Issueへ整理

- `workspace-bootstrap` は依頼済みの新規作成を検証まで進め、既存のファイルや有効な指示を保護します。

- [Project Protection](plugins/happy-coding/skills/project-protection/SKILL.md) ローカルGitでmainへの直接操作と秘密情報の混入を防ぐ設定を診断・導入する。

Project Protectionを利用していた場合は、happy-codingとhappy-previewを更新し、明示呼出しを `happy-coding:project-protection` へ変更してください。既存リポジトリのフックは個別に診断し、移行候補では承認した計画を適用してください。happy-coding 0.12.0 で承認対象から表示用の言語名を外しました。旧版の未適用の計画は一度 `plan` で取り直し、内容を確認してから `bootstrap <root> --apply <plan_hash>` を使ってください。

- 要求から実装: `interview-with-docs`、`domain-modeling`、`to-prd`、`technical-design`、`implement`
- 回答フォーム: [html-questionnaire](plugins/happy-coding/skills/html-questionnaire/SKILL.md)（決まった質問からオフラインHTMLを生成し、回答をJSONで受け取る）
- 言語／ecosystem: `dotnet`、`python`、`typescript`、`rust`、`dotnet-framework-bridge`、`nuget-local`
- framework: `wpf`、`tauri`
- [ui-design](plugins/happy-coding/skills/ui-design/SKILL.md) で画面を設計・評価します。アプリや専用ファイルの[アイコン制作・実寸比較・反映](plugins/happy-coding/skills/ui-design/references/app-icons.md)にも使えます。
- [microsoft-store-readiness](plugins/happy-coding/skills/microsoft-store-readiness/SKILL.md) で、Store 申請予定がない Windows アプリでも[製品名・商標・専用拡張子の重複](plugins/happy-coding/skills/microsoft-store-readiness/references/checklist.md)を調べられます。申請準備では申請項目を点検し、MSIX の設定と配布物を自動検証します。
- [technical-feasibility-research](plugins/happy-coding/skills/technical-feasibility-research/SKILL.md): 固定技術の可否と根拠を確認。採用判断では同じ条件で候補を比べ、利益・負担と推奨を提示
- [to-prototype](plugins/happy-coding/skills/to-prototype/SKILL.md): UI設計案を操作可能なオフラインHTMLで試し、利用者の反応を設計へ戻す
- [linux-deploy](plugins/happy-coding/skills/linux-deploy/SKILL.md) は、実機がなくても配備手順やインストーラーを作成・試験できます。配置・更新の依頼では対象ホストでの実測、実サービス権限での検証、失敗診断・再実行まで扱います。
- 調査・修正: `repo-onboarding`、`debug-and-fix`
- 品質: `deep-review`、`ci-debug`
- [pr-delivery](plugins/happy-coding/skills/pr-delivery/SKILL.md): 明示されたPRのマージから、base同期と安全な対象branch・専用worktree整理まで完了
- [technical-design-review](plugins/happy-coding/skills/technical-design-review/SKILL.md): 実装前の技術設計を目的・要件・契約から独立レビューし、判定と戻り先を提示

技術実現性調査・操作試作・Linux配備は `happy-coding` 0.13.0 へ移りました。旧版を利用していた場合は `happy-coding` を導入・更新し、`happy-preview` も 0.15.0 以降へ更新してください。明示呼出しは `$happy-coding:technical-feasibility-research`、`$happy-coding:to-prototype`、`$happy-coding:linux-deploy` に変更してください。重複が残る場合は旧版の3件だけを無効にしてください。[採用理由と検証範囲](docs/design/THREE_SKILL_PROMOTIONS.md)

依頼に合う個別skillを使います。`coding` routerは廃止しました。旧版で利用していた場合はpluginを更新し、設計は`technical-design`、実装は`implement`等を直接指定してください。

`to-prd`、`technical-design`、`implement`の計画段階は、Markdown正本に加えてオフラインHTMLを作れます。PRDは目的・要件・受入条件と未確定事項の対応、設計書はアーキテクチャの構成・クラス・処理順・状態、計画書はsliceの依存・開始条件・人の確認を、対応表や必要な図で読みやすく示します。小変更では短いMarkdownを使います。[PRDの表示例](plugins/happy-coding/skills/to-prd/assets/example/005_prd/005_PRD.html)、[設計書の表示例](plugins/happy-coding/skills/technical-design/assets/example/001_DESIGN.html)、[計画書の表示例](plugins/happy-coding/skills/implement/assets/example/003_plan/003_PLAN.html)を参照してください。

旧repoのleaf skillをそのまま並べず、独立した利用目的がない詳細は各skillの`references/`へ統合しています。移植判断は[docs/SKILL-PORTFOLIO.md](docs/SKILL-PORTFOLIO.md)を参照してください。

コメントの整理（no-comments）は [implement](plugins/happy-coding/skills/implement/SKILL.md) に「今回の変更でコードの意図が名前から分かるよう整理して」と頼めます。変更せずに確認するときは [deep-review](plugins/happy-coding/skills/deep-review/SKILL.md) を使います。設備固有の理由や公開契約は保ちます。

[implement](plugins/happy-coding/skills/implement/SKILL.md) は明確で低リスクな変更なら実装と検証へ直接進みます。たとえば既存テストが不具合を捉えていれば、同じテストで修正前後を確かめ、影響する既存の動作も確認します。公開契約の変更や移行などでは計画を保存します。計画のみの依頼では実装しません。旧 `implementation-plan` の計画も再利用できます。[判断と移行](docs/adr/0011-integrated-implementation-planning.md)を参照してください。

`technical-design-review`はhappy-previewからhappy-codingへ移動しました。happy-codingを導入・更新し、呼出しnamespaceも変更してください。未使用の`video-game-design`／`unity-beginner-development`は配布を終了しました。既存インストールが自動削除されるとは限りません。happy-previewも更新し、古い登録が残る場合は旧skillを無効化・削除してください。他の試用skillを使う場合はplugin全体を無効化しないでください。[判断と制約](docs/design/017_SKILL_DISTRIBUTION.md)を参照してください。

`implement` と `technical-design` は、手戻りが起きた時に、別の仕事でも役立つ改善を探します。任意の `happy-improvement` が使える場合は、重複を確認し、元の成果や再開点の後に有力な候補だけを短く添えます。返信は不要です。自動投稿はしません。[手戻りfeedback（Preview）の試用条件](docs/design/022_REWORK_FEEDBACK_PREVIEW.md)

### happy-improvement（強化と改善・任意導入）

- `furikaeri`（ふりかえり）: 今日の実績からY／W／T、通常タスク、改善候補を整理

- `improvement-loop`: 選択済みの改善候補を次のタスク、検証、採否判断へつなぐ
- `happy-add-issue`: Happy AI Workへのfeedbackを母艦Issueへ安全に記録
- `skill-eval`: 実務に即した通常課題・難問で、素のモデルや旧版との差、triggerと振る舞いを評価

スキル開発者向けの任意導入です。一般利用の標準導入には含めません。通常のIssue整理はhappy-codingの`github-issue`を使います。implement／technical-designには、feedback先が未導入なら導入待ちせず元の作業を閉じる既存契約があります。これは実セッションでの動作確認済みという意味ではありません。

```sh
codex plugin add happy-improvement@happy-ai-work-marketplace
```

### happy-docs（利用者向け資料・ホームビデオ・任意導入）

- [home-video](plugins/happy-docs/skills/home-video/SKILL.md) は、行事の流れや主役の表情、家族の声を生かして映像を編集します。記念写真やしおりを音楽とともに最後にまとめたり、旅の写真をその日の場面に織り交ぜたりできます。長い行事には章や画像付きの見どころも付けられます。PythonとFFmpegで制作でき、VEGAS Pro 23が使える場合は図鑑から演出も選べます。[制作実例と配布範囲](docs/home-video.md)

- [software-tutorial-video](plugins/happy-docs/skills/software-tutorial-video/SKILL.md) は、初めて使う人が無音でも手順を追える短い操作動画を作ります。採用済みの表現で仕上げるほか、必要に応じて字幕や強調の候補を比較できます。[実制作と検証範囲](docs/software-tutorial-video-preview.md#captureを使った実制作と通常配布)

```sh
codex plugin add happy-docs@happy-ai-work-marketplace
```

旧previewの操作動画スキルを利用していた場合は、`happy-preview` を更新して `happy-docs` を導入し、明示呼出しを `$happy-docs:software-tutorial-video` に変更してください。旧登録が残っている場合は、そのスキルだけを無効化・削除してください。

### happy-preview（試用版）

`pr-delivery`はhappy-codingへ昇格しました。codingとpreviewの両方を更新し、明示呼出しは`happy-coding:pr-delivery`へ変更してください。旧登録が残れば旧skillを無効化・削除し、他の試用skillは維持してください。[採用判断・移行・検証方針](docs/design/021_PR_DELIVERY_PROMOTION.md)を参照してください。

試したい場合だけ、marketplaceの`Happy Preview（試用版）`を導入してください。通常pluginへの同梱や既定導入は行いません。導入後のskillは通常どおり自動選択されます。

- [no-prose](plugins/happy-preview/skills/no-prose/SKILL.md) に「AGENTS.md の指示を点検し、自動で防げる違反を教えて」と頼めます。改修を任せると、検査が違反を拒み正常例を通すことまで確認します。
- [formal-verification](plugins/happy-preview/skills/formal-verification/SKILL.md) で「保存の完了順が逆でも最新の値が残るか」を検証できます。[.NET 10 で試せる全探索例](plugins/happy-preview/skills/formal-verification/references/save-order.md)を同梱しています。
- [game-development](plugins/happy-preview/skills/game-development/SKILL.md) は、届けたい体験に合わせてゲームを試作し、遊びや演出を磨きます。「クイズの正解音を探す場所だけ」でも使えます。[場面別の素材帳](plugins/happy-preview/skills/game-development/references/assets.md) · [使い方と検証範囲](docs/game-development-preview.md)
- [wpf-webview-typescript](plugins/happy-preview/skills/wpf-webview-typescript/SKILL.md): 既存C#とWeb UIの境界、待ち時間、取消し後の入力保持、切断後の再開を設計・検証（実利用検証中）
- [agent-team](plugins/happy-preview/skills/agent-team/SKILL.md) — 指揮役が最新のLuna・Terra・Sol・Astraから担当ごとのモデルと推論量を選び、必要な独立レビューと受け入れ確認まで進める
- [reference-driven-design](plugins/happy-preview/skills/reference-driven-design/SKILL.md) は、原案がない段階から先行製品や過去の実装を調べ、得られた着想と確かめ方を提案します。原案があれば比較し、残す工夫と省く機能を選びます。[試し方と検証範囲](docs/reference-driven-design-preview.md)

初版は基本検証と模擬依頼を確認済みで、実制作での検証はこれからです。試用時は「作りたかったもの、実際の成果、困った点、次に直すこと」を残します。記録に実名や実案件の未加工データは不要です。

極めと残心はhappy-coreへ配置を変更しました。設計・実装には仕事に即した判断を記述し、coreの読込を前提にしません。具体的なUI・保存・計測手順はhappy-codingが所有し、preview未導入でも既存手順を続けられます。[範囲・基本検証・比較方針](docs/design/023_KIME_ZANSHIN_PREVIEW.md)を参照してください。

WPF・WebView2・TypeScript連携の初版は[試用条件と検証範囲](docs/wpf-webview-typescript-preview.md)を参照してください。個人用の同名スキルを使っていた場合、preview導入後は重複利用を避け、呼出しを`$happy-preview:wpf-webview-typescript`へ切り替えてください。

実利用と修正後の確認を経て、採用したskillは通常pluginへ移します。移動先と導入変更はその際に案内します。配布・正式化・公式機能への移行方針は[ADR 0004](docs/adr/0004-preview-plugin-distribution.md)を参照してください。

## 作成途中のworkflow

未完成の案はplugin外の[incubator/](incubator/)で扱います。ここにある候補はインストールされません。旧`pptx`は移植せず、将来のwriting deliverablesを実利用から新規設計します。

## home用AGENTS.md

Codex全体へ適用する指示は、通常 `~/.codex/AGENTS.md` に置きます。Windowsでは `%USERPROFILE%\.codex\AGENTS.md` です。

`configure-codex-home-agents-and-hooks` は管理対象マーカー内だけを更新します。変更がある場合は `--dry-run --show-full` で対象・差分・変更後の全文を手元で確認します。全文には個人の設定も含まれます。承認後に `--apply <plan_hash>` で表示された識別値を渡すと、対象と変更前後の内容を照合し、既存ファイルの控えを作ってから反映します。変更がなければ書き込みません。

配布する[共通の作業方針](plugins/happy-core/skills/configure-codex-home-agents-and-hooks/assets/AGENTS.md)は、`happy-core` の判断軸、依頼の範囲、データの保護、伝え方などを7項目にまとめています。工程の詳細はskillsが担当し、PRDから直接実装へ渡す場合も、省略理由を説明してその内容での実装可否を確認します。同じ範囲で取得済みの許可は聞き直しません。垂直スライスと短縮条件は[共通reference](plugins/happy-coding/skills/implement/references/vertical-slice.md)を参照します。

配布テンプレートの変更、pluginの更新、実homeへの適用、新しい会話での読込確認は別の段階です。テンプレートの更新だけで個人homeへ自動適用されることはありません。設計判断は[ADR 0005](docs/adr/0005-workflow-entry-and-optional-startup.md)に記録しています。

Git設定の案内は依頼がある場合に行い、自動マージの有効化は本人が希望した場合だけ案内します。Hooksは未設定を許容し、候補の影響と差分を確認してから明示承認された項目だけを設定します。

```powershell
uv run --no-project --python 3.14 python plugins/happy-core/skills/configure-codex-home-agents-and-hooks/scripts/home_bootstrap.py --dry-run
```

## 開発

```powershell
uv run --script scripts/validate_quality.py
```

検証入口はPython 3.14と一時環境のPyYAML、Ruff、tyを固定versionで使用します。詳細は [repo quality validation](docs/development/QUALITY_VALIDATION.md) を参照してください。

WSL2の確認範囲は [docs/WSL2.md](docs/WSL2.md) を参照してください。

## ライセンス

MIT License

## 配置変更の移行案内

ADR 0012 に基づく配置変更と、後続の「違和感と想い」の定義です。初回配置変更では本文を維持し、後続変更で判断軸とふりかえり手段を分離しました。coreへの移動を効果検証済みという意味には扱いません。

- `workspace-bootstrap`、`github-issue`: happy-core → happy-coding。
- `improvement-loop`、`happy-add-issue`、`skill-eval`: happy-core → 任意導入のhappy-improvement。
- `yohaku`、`kime-zanshin`: happy-preview → happy-core。
- core/coding/previewを更新し、明示呼出しを新配置のnamespaceとIDへ切り替えてください。移動元の古い登録が残る場合はそのskillのみ無効化・削除し、他のpreview skillまで削除しないでください。自動削除は保証されません。
- 改善・評価・Happy AI Workへのfeedback専用skillが必要な利用者だけhappy-improvementを追加します。一般利用者への自動導入やアクセス制限は行いません。
- `furikaeri`: happy-core → happy-improvement。IDは維持し、表示名を「ふりかえり」にします。coreには判断軸`iwakan-to-omoi`（違和感と想い）を追加しました。その後、余白とコア全体の役割・境界も同じPRで整理しました。

### 任意導入の機能境界と未確認

`furikaeri`と`improvement-loop`は同じ任意pluginに置きます。coreの`understand-intent-behind-concerns`は改善pluginを呼ばず単独で判断軸として使えます。furikaeriは実務に即した判断を本文へ織り込み、coreの参照や導入を前提にしません。導入済みCodexでの動作と効果は未確認です。

通常の実装backlogを整理する`github-issue`はhappy-codingへ移し、標準のcore＋coding導入で配布します。軽いHappy AI Work feedbackへの委譲先`happy-add-issue`は任意plugin側です。未導入なら導入待ちせず元の仕事を閉じる本文上の契約はありますが、実行時の動作は未検証です。

### happy-coreのID移行

スキルの用途がIDから伝わるように、8件の識別子を更新しました。保存済みの明示呼出しやリンクは新IDに置き換えてください。

| 表示名 | 旧ID | 新ID |
| --- | --- | --- |
| 目的と道 | `mokuteki-to-michi` | `choose-path-to-goal` |
| 問いと見極め | `toi-to-mikiwame` | `identify-decision-critical-unknowns` |
| 違和感と想い | `iwakan-to-omoi` | `understand-intent-behind-concerns` |
| 先の先と後の先 | `sennosen-to-gonosen` | `sequence-handoffs-and-dependencies` |
| 極めと残心 | `kime-zanshin` | `verify-completion-and-recover-from-failure` |
| 余白 | `yohaku` | `preserve-room-to-think-and-change` |
| 短歌と俳句 | `tanka-to-haiku` | `refine-without-losing-meaning` |
| Home Bootstrap | `home-bootstrap` | `configure-codex-home-agents-and-hooks` |

以前の `interview-me` も `identify-decision-critical-unknowns` に置き換えてください。旧IDのaliasは配布しません。更新の確認範囲は[配布・更新の確認手順](docs/plugin-update-verification.md#スキル再配置の移行確認adr-0012)を参照してください。
