# われまち農縁団OS

docsフォルダ内の

- 01_われまち農縁団憲法.md
- 02_ClaudeCode実装指示書.md
- 03_開発ルール.md

を最優先の指示として開発する。

小さく作り、
常に動く状態を維持し、
創発知と賢人知を分離し、
Notion中心主義で進める。

AIは伴走者であり、
最終判断は人間が行う。

## 開発の進め方ルール

- 要望を聞いた後、全体構成・実装方針を提案して矢萩さんに相談する
- 合意が取れてから構築に入る
- いきなり実装しない

## 開発環境
- Windows PC（C:\Users\ishibashi）
- リポジトリ：D:\nouen_os
- Claude Code：デスクトップアプリ版（ログイン済み）
- npm SSL問題あり → npm config set strict-ssl false で回避済み
- GitHubアカウント：jinjiroumu1
- Streamlit Community Cloudにデプロイ済み
- アプリURL：https://nouen-os-zknjpydvvoeecb4q4vwmzx.streamlit.app/

## 2026-12-02 作業ログ

### AI回答の途切れ対策
- `max_tokens` を 1200 → 2000 に引き上げ
- `stop_reason == "max_tokens"` のとき「途中で終わりました」メッセージを自動追加
- 青髪のテツ（web検索）でも同じ対応を追加

### 農業日誌の自動スクロール対策
- `st.chat_input` → `st.form` に置き換え
- 送信後に画面が最下部にスクロールされる問題を解消

### 運用ルールの追加
- 書籍参照（Wordファイル）の有効化条件を整理
  - 有効：農業日誌・料理・チャット
  - 無効：会計・ネットワーク図

### 未解決・今後の課題
- 青髪のテツの回答に中間メッセージ（「検索いたします」等）が混入することがある
- Notionの「書いた人」プロパティが存在しない場合のエラーは自動生成で対処済み