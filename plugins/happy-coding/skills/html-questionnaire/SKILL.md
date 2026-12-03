---
name: html-questionnaire
description: 回答をJSONで受け取れるオフラインHTML質問票を作る。質問内容が決まり、フォームでまとめて渡したいときに使う。
---

質問確定後、単一のオフラインHTMLを作る。1〜2件の追加確認は会話で済むならそのまま進める。

1. 案件repoに[質問定義](references/definition.md)を書く。同じ質問のIDと選択肢コードは後続版でも維持し、意味が変わった質問には新しいIDを付ける。
2. 案件repoのPython実行入口と入出力パスで `<python> <skill>/scripts/render_questionnaire.py questions.py questions.html` を実行する。入力は `QUESTIONNAIRE` のPythonリテラル読み込みのみ。
3. HTMLをローカルで開き、必須欄が空なら確定できないこと、補足欄が該当する選択肢でのみ必須になることを確認する。回答プレビュー、コピー（自動が使えなければ手動）、JSONダウンロードを試し、`form_id` と質問IDを定義と照合する。

案件名・業務データ・回答は共通の `assets/`・`scripts/` の外に置く。HTMLと回答JSONは案件repoの規則に従って保存する。回答者によるコピー・添付と保管方法を説明する。
