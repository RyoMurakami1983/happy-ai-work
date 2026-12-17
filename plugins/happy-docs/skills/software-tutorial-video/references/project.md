# 入力と再編集

画面収録と短い原稿から、上部字幕、ナレーション、BGM、読みの確認用動画を作る。収録済みのカーソルやクリックをそのまま使い、画面収録の音は混ぜない。案件の素材・辞書・フォント・色はリポジトリ外に置く。

## 最短の使い方

Python 3.11 以上と Pillow、パス上の ffmpeg と ffprobe、日本語のフォントを使う。案件フォルダーで実行し、<skill> をスキルの実際のパスに置き換える。出力先は新規または空のフォルダーを指定する。既存の成果物がある場合は別名にする。

```powershell
$make = "<skill>/scripts/make_video.py"
python $make project.json trial
python $make project.json checked --previous trial --mode final
```

1. 初回の `preview.mp4` で操作と字幕を確認する。`review.mp4` があれば、担当者が表示された想定の読みと本番に使う一文の音声を聞き比べる。BGM は入らない。
2. 聞いて問題なかった項目だけ `trial/review.json` の `approved` を `true` にする。訂正は元の `project.json` の `reading` に一文の読みを書く。録り直す場合は音声と原稿を差し替える。合成に切り替える場合はその場面の `voiceFile` を外す。
3. 前の出力を `--previous` で渡す。原稿・読み・音声が変わると再確認になる。`--mode review` なら確認動画だけ作れる。`--mode final` は未確認候補が残ると確認動画を作って終了コード 2 を返す。生成失敗は 1。完成版も映像と音声を通して確認する。

## 一括検査の確認

`qc/report.json` に原音照合件数、未承認件数、デコード済みの動画の尺・解像度・フレーム数と確認用ファイル名が残る。`qc` の一覧画像は各場面の中間時点と指定済みのクリック時点、読み確認用は各発話の開始時点を示す。試聴は同じフォルダーの動画別の連番 WAV を順にすべて聞く。各ファイルは完成動画の音声をモノラル16 kHz に変換して最大12秒で分割したもの。原音や本編は変更しない。機械検査で発音や人の承認は判定しない。

## 入力例

パスは設定ファイルからの相対指定か絶対指定。時刻は秒。クリックがある場面では `click` に動画の先頭からの秒数を指定する。音声なしの場合は `voice` から `voiceFile` までの音声項目を省く。

```json
{
  "screen": "screen.mp4",
  "font": "font.ttf",
  "seconds": 8,
  "fps": 30,
  "credit": "音声の提供元",
  "music": "music.wav",
  "musicDb": -20,
  "endLabel": "完了",
  "readings": {"受付番号": "うけつけばんごう"},
  "segments": [
    {"start": 0, "end": 4, "caption": "受付番号を入力",
     "voice": "受付番号を入力します。", "voiceStart": 0.4, "voiceFile": "01.wav"},
    {"start": 4, "end": 8, "caption": "登録済みを確認",
     "voice": "登録済みに変わりました。", "voiceStart": 4.3, "voiceFile": "02.wav"}
  ]
}
```

- **音声**　録音は同一レートのモノラル16bit PCM WAV と、同名の UTF-8 原稿 `01.txt` を用意する。原稿は `reading` があればその文、なければ `voice` と一致させる。音量は各場面の `gainDb` で調整できる。発話は字幕の境界を越えてもよい。発話同士の重複や末尾の切り捨てはエラーになる。
- **音声合成**　`voiceFile` を省き `--tts-python` に音声合成環境の Python 実行ファイルを指定する。既存の [合成スクリプト](../scripts/narrate.py) を使用する。`tts` に `speaker`、`style`、`model`、`speed` を指定できる。利用条件に合うクレジットを入力する。実行環境や既定モデルを変更したときは `--previous` を外して再合成する。
- **確認語**　`dictionaries` に「表記 → 読み」の JSON ファイル名を配列で渡せる。配列の後の辞書、案件の `readings`、場面の `readings` の順で上書きする。辞書の読みを合成にも使うには `applyReadings: true` を指定する。一文の `reading` が最優先。英数字、単位、一部の地名・施設名などは自動抽出の候補。固有名詞の網羅や正誤の判定はできない。要注意の発話は場面に `review: true` を付ける。
- **映像**　既定は画面の外に帯を追加する。収録に空き帯がある場合だけ `reservedBand: true` と `bandHeight` を指定する。標準は幅の7.5%。`colors` の `paper, ink, accent, muted, line, empty, active` で配色を渡す。`endLabel` は最後の場面に出す任意の完了表示。`introLabel` を指定すると先頭を導入として扱い、導入・完了を除いた操作数を表示する。
- **音楽**　`music` がなければ無音または声だけ。短い曲はループする。`musicDb` は元音源からの増減量。音量やフェードを調整済みの素材には `musicDb` と `fade` を両方 0 にする。

出力には字幕 `titles.srt` と `header.mp4`、場面ごとの音声、結合した `narration.wav`、ミックス、確認結果が残る。[原音照合](../scripts/check_narration.py) で結合後の全サンプルと無音区間を確認する。原音自体にある雑音の判断は試聴で行う。`timeline.json` は収録映像・音楽・フォントを元の場所から参照し、出力した音声で再生産できる。
