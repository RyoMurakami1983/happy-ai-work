# 操作動画の試用と検証

[スキル本体](../../plugins/happy-docs/skills/software-tutorial-video/SKILL.md) と [入力設定](../../plugins/happy-docs/skills/software-tutorial-video/references/project.md) を参照。
旧コマンドは同じ処理を呼び出す。環境変数 `TUTORIAL_FONT` にフォントの絶対パスを指定し、`python -B -m unittest discover -s tests -p test_tutorial_video.py -v` で実動画を含めて検査する。
