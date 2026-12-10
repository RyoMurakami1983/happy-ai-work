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
