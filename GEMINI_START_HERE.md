# Gemini Antigravity 研究開始ガイド

このフォルダだけを開き、handoff/GEMINI_INITIAL_PROMPT.mdを初期指示として使う。最初に読む範囲は本ファイル、AGENTS.md、docs/research_context、docs/research_rules、data/README.md。資料の来歴を記録したhandoff内CSVは管理用。

1. G-Reviewで定義と識別上の難点を整理する。
2. G-Designで仮説、対照、観測時点、反証条件、必要量、チェックリストを自分で作る。案をoutput/に日付付きで保存する。
3. 研究者が草案の保存を確認した後、連携フォルダのstage2で旧方法・結果と照合する。差分と重複はGemini専用の引継ぎ記録に書く。

初回の作業範囲は資料・設計のローカル作成。ツール権限はこのフォルダの読み書きに限定し、ネットワーク・自動アップロード・実行の自動承認・他フォルダの一括アクセスを無効にする。この構成は発想を守るための読み順で、実データでの独立再現やOSの隔離そのものを意味しない。
