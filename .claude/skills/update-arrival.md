---
name: update-arrival
description: /update-arrival コマンド - buyer-central.comから入庫済み注文をスクレイピングし、Googleスプレッドシートの到着日を更新してSlack通知を送信する
user_invocable: true
---

# 到着日更新コマンド

buyer-central.comの入庫済み注文をスクレイピングし、仕入管理シートの到着日を自動更新する。

## 実行手順（2026-10-23更新）

```bash
cd /Users/wadaatsushi/Documents/automation/procurements/automate-yiwu
python3 refresh_arrivals.py
```

`shared/yiwu-arrivals` がログイン済みChrome拡張機能で全ページ取得し、件数と重複を検証してから
既存の `GSheet` で到着日を更新する。Chrome取得は `claude --chrome`、Codexから直接操作するときは
Playwright MCP `--extension` でもよい。通常は上のCLIを呼ぶ。

Cloudflare Turnstile 導入後は独立した Playwright ブラウザでの新規ログインは使わない。
ログアウトしていたら人にログインを依頼し、タイムアウトを緩和して回避しない。
取得が不完全なら失敗として止め、古い情報で納品指示を出さない。自分で開いた作業タブだけを閉じる。

到着日の実行日補完と「受領中」の扱いは既存の更新規則を維持するが、納品指示前の判定では
**対象行の全注文番号が今回の「受取済み」で確認できること**を追加で検証する。
梱包依頼時の未到着照会・返信反映の順序と、Chatworkで到着確認できた荷物の扱いは
[request-shipment](/Users/wadaatsushi/Documents/automation/procurements/management-helper/.agents/skills/request-shipment/SKILL.md) に従う。

## 自動実行

launchdで毎朝6時に `refresh_arrivals.py` を実行する。
- plist: `~/Library/LaunchAgents/com.wadaatsushi.yiwu-scraper.plist`
- ログ: `/tmp/yiwu_scraper.log`
- Chromeが起動し拡張機能が接続可能で、YPにログイン済みであることが必要。
- 失敗は非ゼロ終了し、既存ラッパーの通知・定期実行ログへ反映する。
- `/request-shipment` の一覧取得前と `batch-labels` の送付前にも毎回同じCLIで確認する。

## 処理内容

1. Googleスプレッドシート「仕入管理」から状態が「未発送」かつ到着日が空の行を取得
2. buyer-central.com にログインし、「受取済み」「受領中」両タブの注文一覧をスクレイピング
3. 注文番号をマッチングし、到着日（MM/DD形式）をシートに書き込み
   - 入庫日がある行はその日付を使用
   - 入庫日が無い行（受領中・入庫日未確定の受取済み）は**実行日（今日）**を到着日として使用
4. 更新した行ごとにSlackへ入庫完了通知を送信
5. シート全行の注文番号と比較し、サイトにあるがシートにない注文番号を商品名付きで一覧表示

## 注意事項

- 対象タブは「受取済み(数字)」と「受領中(数字)」の2つ（`RECEIVED_TAB_PATTERNS`）
- 入庫済みタブの表示名は「受取済み(数字)」（旧「入庫済み(数字)」から変更あり、両対応済み）
- 入庫日は行全体テキストから `入庫：YYYY-MM-DD HH:MM:SS` を正規表現抽出する（td列位置はサイト改修で変わるため固定しない）
- 「受取済み」タブでも `入庫：` ラベルはあるが日付値が空の行が存在する。この場合も実行日で到着日を補填する（`_fill_missing_dates`）
- 到着日は一度埋まれば `未発送かつ到着日空` の抽出条件から外れるため、実行日は初回検知時に1回だけ確定し、再実行で上書きされない
- Keepa `images` フィールドからの画像取得にフォールバック対応済み（`imagesCSV` が空の場合）
