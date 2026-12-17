# 場面別の素材帳

まず「何を知らせたいか」で引く。右列は検索の出発点。各サイトで試す言葉であり、実在するファイル名ではない。候補が多ければ、音色と配布条件の両方で選び、第一候補と異なる音が欲しいときの代案を示す。

## 効果音と音楽の入手先

| ゲームの場面 | 探す場所 | 試す言葉・聴きどころ |
| --- | --- | --- |
| 決定・戻る・正解 | [Springin’ Sound Stock のボタン・システム](https://www.springin.org/sound-stock/category/system/) · [規約](https://www.springin.org/sound-stock/guideline/) | 正解、選択、キャンセル。短い音で高低を対にする |
| コイン獲得・ジャンプ | [効果音工房](https://umipla.com/) · [規約](https://umipla.com/利用規約/) | アイテム、ジャンプ。連続取得で耳に残りすぎないか |
| 殴る・防御・必殺技 | [効果音ラボ](https://soundeffect-lab.info/) · [規約](https://soundeffect-lab.info/agreement/) | 戦闘、打撃、剣。予備動作と命中を分ける |
| レトロな電子音 | [くらげ工匠](http://www.kurage-kosho.info/) | ビープ、電子音。公式サイトの到達と規約は要再確認。[名称の確認先](https://indieindex.dev/ja/tools/kurage-kosho/) |
| 扉・乗り物・街の生活音 | [On-Jin ～音人～](https://on-jin.com/) · [規約](https://on-jin.com/kiyaku.php) | ドア、鉄道、雑踏。場面までの距離に合う響き |
| 開始・クリアの短い旋律 | [OtoLogic](https://otologic.jp/) · [規約](https://otologic.jp/free/license.html) | ジングル、成功。次の画面までの長さ |
| 謎解き・怪談・緊張 | [ポケットサウンド](https://pocket-se.info/) · [規約](https://pocket-se.info/rules/) | 不穏、時計、心音。台詞を邪魔しない間隔 |
| RPGの街から戦闘へ | [魔王魂](https://maou.audio/) · [規約](https://maou.audio/rule/) | フィールド、戦闘、ファンファーレ。曲を切り替えた時の音量差 |
| 会話・日常・メニュー | [OpenTracks（旧DOVA-SYNDROME）](https://opentracks.com/) | 穏やか、日常、ループ。作者の個別条件も見る |
| SF兵器・重い衝撃音 | [Sonniss GameAudioGDC](https://sonniss.com/gameaudiogdc/) | impact、sci-fi。対象年の収録一覧を先に調べ、大容量の一括取得を避ける |
| ドット絵に合う音や素材一式 | [OpenGameArt](https://opengameart.org/) · [FAQ](https://opengameart.org/content/faq) | 8-bit、RPG pack、tileset。素材ごとの作者とライセンスを見る |
| 足音・雨・機械の実録 | [Freesound](https://freesound.org/) | footsteps gravel、rain loop、servo。録音ごとに雑音と利用条件を確認 |

## 絵を用意する・音を作る

- **描き方を選ぶ**。波紋、星、足場など、動きや判定と形を揃えたいものはプログラムで描くと調整しやすい。固定の絵も、少ない色のドット絵なら文字の並びを色に対応させて描ける。細かい表情や筆致が魅力なら原画を使い、光や揺れだけコードで重ねる手もある。
- **キャラ・背景**。手持ち素材やOpenGameArtも候補。画像を生成するなら視点、画面上の大きさ、色数、光源、透過の要否を渡す。背景は手前の敵や弾と明度を分ける。
- **歩行・攻撃・タイルマップ**。[Agent Sprite Forge](https://github.com/0x0funky/agent-sprite-forge) は制作手段の候補。導入済みか確かめる。連番画像はセル寸法、向き、枚数、足元の基準点、攻撃が当たるコマを指定する。実寸でループさせ、足の滑り、端の欠け、タイルの継ぎ目を見る。
- **既製音にない動作**。[ElevenLabs](https://elevenlabs.io/sound-effects) や [Adobe Firefly](https://www.adobe.com/jp/products/firefly/features/sound-effect-generator.html) には物体、動作、距離、長さ、余韻を渡す。例は「近くで貝殻が石に一度当たる乾いた音、0.3秒、背景音なし」。単純な通知音ならローカル合成も候補。

## ゲームの音楽を作る

[ゲームの音楽と効果音](audio.md)で、Sunoでの生成、既存曲の編集、短いループと効果音の使い分けを扱う。

## 採用時に残すもの

1. 配布ページと現行規約で、今回の用途（有料販売、広告、改変、ゲームへの同梱、公開リポジトリでの原本配布など）を区別して確認する。無料表示だけで判断しない。生成物は生成時のプランと条件も見る。未確認なら候補に留め、自作音や仮画像で進める。
2. プロジェクトの既存の記録先に、使う場面、ファイル、作品名・作者、個別URL、規約URL・版、確認日、加工内容、必要な表記と掲載先を残す。配布用クレジットに反映し、同梱を許されていない原本が配布物や履歴に入らないようにする。
