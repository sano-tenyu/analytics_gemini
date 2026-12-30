# analytics_gemini

野球の流れに関する並行研究のローカル作業環境。[開始ガイド](GEMINI_START_HERE.md)から始める。研究の草案はoutput/に作成し、成果の要約を研究者経由で連携フォルダのGemini欄に提出する。

初期の入力契約とダミーテストはPython 3.9以降の標準ライブラリだけを使用する。

    python3 -B tests/test_input_contract.py

作業環境の構築が必要になった時は専用フォルダ内で python3 -m venv .venv を使い、追加依存は研究者の承認後にrequirementsへ記録する。既存Codex仮想環境やユーザー設定からの継承は不要。過去コードは照合側のテキスト資料を参照。
