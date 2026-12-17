# 収録・字幕編集・書き出し

Captureで作る基準映像は字幕なしのWebMを使用できる。字幕案を載せ替える場合は、字幕なしの基準映像と字幕ファイルを別に保管する。字幕が黒帯に収まるならSRTでも文言と時刻を管理できる。任意位置の吹き出しや丸囲みを映像に重ねる場合は、ASSまたは同等の編集トラックで位置、表示区間、色を分けて管理する。フリーズフレームで尺が変わる場合は、その前後の字幕とクリックマーカーを実映像に合わせ直す。

## Windowsで収録する

画面収録ツールで対象ウィンドウまたは領域を指定し、短い試し撮りでカーソルと開いたメニューまで入るかを確認する。FFmpegの `gdigrab` でウィンドウが空白になったりポップアップが映らなかったりする場合は、対象アプリを前面に出し、映してよい領域だけを座標で指定できる。次の座標と寸法は例。対象領域、フレームレート、収録時間を作業に合わせて変える。

```powershell
ffmpeg -n -f gdigrab -framerate 25 -draw_mouse 1 -offset_x 0 -offset_y 56 -video_size 1280x720 -i desktop -t 30 -an -c:v libx264 -pix_fmt yuv420p capture.mp4
```

## 同じ映像に比較字幕を載せる

FFmpegで実行する場合、`ffmpeg -filters` で `ass` フィルターを確認する。字幕はUTF-8で保存し、字幕に含まれる文字を表示できる導入済みフォントを指定する。既定フォントへの置き換えや改行は、出力フレームで確認する。フィルター内のパス解釈を避けるため、字幕ファイルのある作業フォルダで実行する。WebMを使う場合は入力ファイル名を置き換える。画面外に黒帯を設ける場合は `ass` の前に `pad` を適用し、字幕の配置とASSの解像度を黒帯込みの出力サイズに合わせる。

```powershell
ffmpeg -n -i master.mp4 -vf ass=variant-a.ass -map 0:v:0 -map '0:a?' -c:v libx264 -pix_fmt yuv420p -c:a copy -fps_mode passthrough -movflags +faststart variant-a.mp4
ffprobe -v error -show_entries format=duration:stream=codec_type,width,height,avg_frame_rate -of compact variant-a.mp4
ffmpeg -v error -xerror -i variant-a.mp4 -f null -
```

`-n` は出力先が既にある場合の上書きを防ぐ。`-fps_mode passthrough` はフレームの表示時刻を引き継ぐ。尺や音声の有無を照合し、元と出力のフレーム時刻を厳密に比べる場合は、双方で `ffprobe -select_streams v:0 -show_entries frame=best_effort_timestamp_time -of json` を使う。音声がある場合はコピーし、MP4に入らない形式なら素材に合うコンテナか再エンコードを選ぶ。デコード検証でファイルエラーを調べ、別途再生して文言、文字化け、クリック同期、操作対象の見え方を確認する。

## 音声

- 字幕は短い要点、ナレーションは操作の理由や結果に使う。短い試聴で声と読みを決め、場面別の音声が尺を超えたら文や間を調整する。字幕の位置変更や音声の差し替えで再収録しなくて済むよう、原稿と各素材の開始秒・長さを残す。
- 日本語の社内紹介なら、親しみやすい声の候補に VOICEVOX のずんだもん（ノーマル）がある。専用環境の Python（Windows の配置例は C:/tools/video-production/voicevox-core/.venv/Scripts/python.exe）で [読み上げ](../scripts/narrate.py) を使える。モデル、辞書、ランタイムは環境側に置く。[ソフトウェア](https://voicevox.hiroshiba.jp/term/)と[音源](https://zunko.jp/con_ongen_kiyaku.html)の条件を確認し、該当版の動画内などに「VOICEVOX:ずんだもん」と表示する。
- BGM は再利用できる曲を優先する。静かなピアノ風の曲なら [Gentle Piano](../scripts/gentle_piano.py) で尺に合わせて生成できる。ナレーションに重ねるときは伴奏を約20 dB下げた状態から試聴し、声が埋もれず音割れしないよう調整する。音声なしの依頼では追加しない。

例。出力先は案件ごとの空きファイルを指定する。読み上げは1場面分、伴奏は動画全体の秒数で作る。読み上げには CORE の仮想環境の親か VOICEVOX_CORE_DIR に公式配布の open_jtalk_dic*/sys.dic、voicevox_onnxruntime-*/lib/ 配下のライブラリ、0.vvm を用意する。

```sh
python scripts/narrate.py line.txt scene.wav
uv run --script scripts/gentle_piano.py piano.wav --seconds 90
```

### ナレーションの結合と異常検知

同じ形式の場面別PCM WAVを、音量加工・BGM合成前に[結合・検査](../scripts/check_narration.py)する。開始秒を整数のサンプルフレームに丸めてからバイト位置に変換する。秒数から直接バイト数を切り捨てると、1バイトのずれでも激しい雑音になる。

```sh
python scripts/check_narration.py voice.wav --create --seconds 30 --clip 0.4 intro.wav --clip 17.4 action.wav
```

既存トラックは `--create` を外して検査する。開始順に全場面を指定し、原音と間の無音が一致しなければミックスを止め、原音から組み直す。加工後や圧縮後は完全一致しないため、完成動画の各場面を原音と聴き比べる。デコード成功だけで音質を判断しない。
