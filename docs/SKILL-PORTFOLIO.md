# Skill portfolio

## 判断基準

公開skillは、利用者が独立した目的として依頼し、他skillと異なるworkflow・検証・riskを持つものに限定します。単なる詳細知識は`references/`、常時守るrepo契約は`AGENTS.md`、機械的な品質条件はCIへ置きます。

## アプリの命名とアイコン制作

happy-coding 0.17.0 で `app-naming` と `app-icon-design` を廃止した。命名から実装までの少数の比較試行では、独立スキルによる手戻りの減少を確認できなかった。必要な手順は利用場面に合わせて次の2か所にまとめた。

- Windows アプリの製品名・商標・拡張子の調査は [申請点検表](../plugins/happy-coding/skills/microsoft-store-readiness/references/checklist.md) に収録した。命名だけの依頼では申請作業を開始しない。
- アイコン制作・実寸比較・反映は [ui-design](../plugins/happy-coding/skills/ui-design/SKILL.md) が扱う。比較ツールの呼び出し先は [ui-design/scripts/compare.py](../plugins/happy-coding/skills/ui-design/scripts/compare.py) に変わる。

0.18.0 では [workspace-bootstrap](../plugins/happy-coding/skills/workspace-bootstrap/SKILL.md) が Windows 向けデスクトップアプリの初期設定時に[命名調査の指示](../plugins/happy-coding/skills/microsoft-store-readiness/assets/AGENTS.fragment.md)を対象範囲に組み込む。既存プロジェクトではプラグイン更新だけで指示ファイルは変わらない。初期設定を再実行し、適用先と差分を確認する。調査を伴わない案出しやアイコン制作だけの依頼は対象外。

## Microsoft Store 申請準備

happy-coding 0.16.0 で追加した [microsoft-store-readiness](../plugins/happy-coding/skills/microsoft-store-readiness/SKILL.md) は、初回申請・更新の不足を配布方式ごとに特定し、修正後の提出物で再確認する。MSIX の静的検査が通っても、実機・Partner Center・認定の未確認事項を残せたかで評価する。

同一製品の複製で、未準備の状態と不備を含む状態からの比較を行った。所有者の指定で happy-coding に収録し、[通常の昇格条件](adr/0004-preview-plugin-distribution.md)の複数案件での試用実績には数えない。別製品、特に MSI / EXE での試用時には、調査漏れ・誤検出・手戻りを確認する。

## 今回追加した公開skill

- 継続改善: `furikaeri`、`improvement-loop`、`skill-eval`
- Issue intake: `github-issue`、`happy-add-issue`
- 言語／ecosystem: `dotnet`、`python`、`typescript`、`rust`
- .NET専門workflow: `dotnet-framework-bridge`、`nuget-local`
- framework: `wpf`、`tauri`
- 横断workflow: `repo-onboarding`、`debug-and-fix`
- 回答フォーム生成: `html-questionnaire`
- 開発成果物: `to-prd`、`technical-design`、`implement`

## プレビュー配布

余白と極めと残心はADR 0012に基づきhappy-coreへ移動した。本文の再定義と効果検証は別変更であり、移動を実利用検証PASSとは扱わない。基本検証後の試用と正式化は[ADR 0004](adr/0004-preview-plugin-distribution.md)に従う。

`technical-feasibility-research`、`to-prototype`、`linux-deploy`は[実案件での試用を経て通常配布](design/THREE_SKILL_PROMOTIONS.md)へ移した。`to-prototype`はUI設計案の操作と状態を実装前に試し、反応を設計へ戻す。初版は共通のHTML土台と初期化・基本検証だけを提供し、案件の画面構成を共通テンプレートで固定しない。

`technical-design-review`はhappy-codingへ昇格する。実装前の設計案を目的・要件・契約から検証し、判定と戻り先を返す独立目的を持つ。設計を作る`technical-design`、実装差分を検査する`deep-review`とは入力と判定対象を分ける。[設計・試用条件](design/007_TECHNICAL_DESIGN_REVIEW.md)を参照する。

## 極めと残心の境界

`verify-completion-and-recover-from-failure`は、受理・進行・確定・失敗／結果不明をつなぎ、相手が待つ・進む・戻るを判断できる応答と終わり方を扱うcore skill（配置のみ変更、効果は未実証）。表現・構造を研ぐ`refine-without-losing-meaning`、情報量と見せ方を整える`preserve-room-to-think-and-change`とは目的を分ける。UI状態・技術contract・実装検証の具体策は既存coding skillが所有し、非機能品質全般を新skillへ集約しない。[試用・比較・撤回条件](design/023_KIME_ZANSHIN_PREVIEW.md)に沿い、独立skillとしての価値は実利用と比較で判断する。

## 余白の境界

`preserve-room-to-think-and-change`は、人が正しく理解・判断・行動できる情報量と見せ方を整える。文章の企画や主張・構成の深い推敲は対象外とし、領域固有の判断・検証は対象skillが担当する。実装の簡素化は依頼範囲にある場合だけ扱う。

homeの常設原則は`configure-codex-home-agents-and-hooks/assets/AGENTS.md`、読者に合わせた調整は余白へ分ける。両者は単独でも使え、他の圧縮skillを必須にしない。配置と試用条件は[設計記録](design/005_YOHAKU.md)を参照する。

## 配布変更（2026-11-03）

`technical-design-review`は実利用と既存評価の範囲を整理し、通常配布へ移動する。未使用の`video-game-design`、`unity-beginner-development`は所有者の依頼で配布を終了する。過去の設計・評価・利用記録は保持し、削除した配布物はGit履歴から復元できる。[判断根拠・未確認範囲・移行](design/017_SKILL_DISTRIBUTION.md)を参照する。

## 既存skillへ統合したもの

| 旧skill | 統合先 | 理由 |
| --- | --- | --- |
| `safe-refactor` | `implement/references/safe-refactoring.md` | 実装中のrefactor modeであり、独立起動の利用実績が薄い |
| `deep-review-preflight` | `deep-review/references/preflight.md` | 同じレビュー目的の前処理 |
| `modularity-review` | `deep-review/references/modularity.md` | 深いarchitecture reviewの一観点 |
| `modern-cs`、`type-perf`、`cs-concurrency`、`.NET setup` | `dotnet/references/` | .NET作業中に必要時だけ読む詳細知識 |
| WPF MVVM、secure config | `wpf/references/` | WPFという一つの利用目的を分割しすぎない |
| Tauri setup、sidecar、Windows distribution | `tauri/references/` | 同じ配布経路の段階差 |
| local NuGet pack／consume leaf | `nuget-local/references/` | producer／consumer modeは一つのlocal package検証目的に属する |
| `empirical-prompt-tuning` | `skill-eval/references/prompt-evaluation.md` | behavioral評価という同じ利用目的の高度なmode |
| `implementation-eval-gate` | `implement/references/eval-checklist.md`と動的subagent | slice評価は実装工程内のroleであり、独立した利用目的ではない |

## Workflow再編

- `to-prototype`は操作可能な試作と観察からUI設計を検証する。画面方針を決める`ui-design`、質問への回答を収集する`html-questionnaire`とは目的と検証条件を分ける。HTMLの生成だけで設計合意や実装承認とは扱わない。
- `html-questionnaire`は、決まった質問から回答用のオフラインHTMLを生成し、回答をJSONで受け取る。`interview-with-docs`は、インタビューを通じて質問と要件の合意を進める。公開サイトやサーバー保存はフォーム生成の範囲に含めない。
- `domain-modeling`は、用語の説明・相談には会話で答える。用語集の整備を任された場合や適用規約で必要な場合に`CONTEXT.md`等を更新する。モデル化では合意済みの目的・要件から業務上の契約を導き、条件・境界をドメイン文書に残す。目的・要件の正本は`to-prd`、技術構造は`technical-design`が担当する。[再定義の判断記録](design/006_DOMAIN_MODELING.md)を参照する。
- 旧`design-and-plan`は、構造判断を行う`technical-design`と実行順を作る`implementation-plan`へ分割した。その後、実行順の計画は`implement`へ統合し、旧skillは配布外へアーカイブした。
- 旧`debug`は、原因説明で止まらず元症状をgreenへ戻す`debug-and-fix`へ置換した。
- 各skillは暗黙選択を維持する。書込みskillの安全性はskill discoveryを無効化せず、実際の操作前の権限確認で守る。

## Coding routerの廃止（2026-09-22）

利用者が使用しないため、`coding`の配布を終了する。個別skillを直接利用できるので代替routerは新設しない。関連する入口と専用の検証を除去する。`interview-with-docs`の用語整理／条件付きモデリングは、不要な正式モデリングを避ける独立した役割があるため維持する。設計レビューも必要な案件で個別に利用する。

## Writing skillsの廃止（2026-10-01）

所有者が使用していないため、`writing-plan`、`draft-writing`、`deep-edit`の配布を終了する。少数の合成課題4組による比較でも明確な追加価値は確認できなかったが、一般的な無効性や実行性能の改善を示す評価とは扱わない。代替の統合skillは新設せず、起動候補と保守対象を3つ減らす。過去の評価・判断記録は当時の記録として保持する。

## 移植しないもの

- `copilot-authoring`: 公式`skill-creator`と競合し、Copilot instructions／agent前提が残る。
- `pptx`: 大きな旧資産を移植せず、将来のwriting deliverablesとして新規設計する。
- `knowledge-capture`: 利用実績が薄く、`domain-modeling`、repo docs、外部knowledge pluginと重なる。
- GitHub PR／CI wrapper: 公式または導入済みGitHub pluginと重なる。IssueはAPI wrapperを再実装せず、現repoの実装backlogとHappy AI Workへの軽いfeedbackという異なるintake判断だけを公開skillとして持つ。
- 固定custom agent: Codexの動的subagentまたは独立再読を使う。

## 将来の昇格条件

`incubator/`から試用配布への条件は[ADR 0004](adr/0004-preview-plugin-distribution.md)に従います。通常pluginへの採用は、次を満たして判断します。

1. 異なる実作業で複数回使われた。
2. triggerを一文で他skillと区別できる。
3. 独自の判断、検証、riskがある。
4. referencesへの統合だけでは利用者が迷う。
5. realistic promptで期待する起動と非起動を確認した。
