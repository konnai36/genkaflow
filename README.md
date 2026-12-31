# GenkaFlow

原価計算シミュレーションシステム／製造業向け統合経営管理システム。v0.1.0（試行版）

## できること

- 商品マスター（商品コード、商品名、初期在庫数量）
- 月次生産・販売数、販売単価、5種類の製造原価、変動販売費
- 月次の固定販売管理費・支払金利
- 売上・貢献利益・営業利益・税引前利益の管理会計試算
- 商品別採算と販売数量ベースの固定費/金利配賦
- 営業損益分岐点、月次在庫数量、CSV出力
- 空のDBに架空サンプルを投入（実在企業の原本を同梱しない）

## OMV / Docker Compose

Docker Engine と Docker Compose v2 がある OMV サーバーで実行します。
リポジトリのルートで次を実行します。既存の .env がある場合は上書きしないこと。

```sh
git clone https://github.com/konnai36/genkaflow.git /srv/genkaflow
cd /srv/genkaflow
umask 077
if [ ! -f .env ]; then
  printf 'GENKA_USER=admin\nGENKA_PASSWORD=%s\nPOSTGRES_PASSWORD=%s\nGENKA_BIND=127.0.0.1\nGENKA_PORT=8085\n' "$(openssl rand -hex 20)" "$(openssl rand -hex 24)" > .env
fi
docker compose config -q
docker compose up -d --build
docker compose ps
```

Webアプリは初期設定でホストの127.0.0.1:8085だけに公開します。
サーバー自身のブラウザでは http://127.0.0.1:8085/ 。
遠隔からは SSH ポート転送を推奨（手元PCで実行）。

```sh
ssh -L 8085:127.0.0.1:8085 your-user@OMV_HOST
```

ブラウザで http://localhost:8085/ を開き、.env の GENKA_USER と GENKA_PASSWORD でログインします。
LANで直接使う場合は、TLS終端とファイアウォールを設定してください。HTTP Basic認証はHTTPSなしでは安全でないため、インターネットに直接公開しないこと。Cloudflare Tunnel を使う場合は認証済み利用者限定の Access ポリシーを設定し、HTTPS経由でのみ接続してください。企業データの公開や複数会社での運用はまだ不可です。

公開リポジトリには実在企業のExcel、データのCSV、バックアップ、.envをコミットしないでください。

## 初回利用

データのない状態で起動します。まず架空サンプルで画面を確認できます。
実データで始める場合は商品、月次生産・販売実績、月次経費の順に手動登録してください。
サンプル投入は空のDBでのみ可能です。検証用DBを本番に流用しないでください。

## 計算ルール（管理会計・標準単価方式）

- 売上 = 販売数量 × 平均販売単価
- 販売分製造原価 = 販売数量 × 当月の標準製造単価（材料・包装・労務・製造経費・外注費）
- 貢献利益 = 売上 − 販売分製造原価 − 変動販売費
- 営業利益試算 = 貢献利益 − 固定販売管理費
- 税引前利益試算 = 営業利益試算 − 支払金利
- 営業損益分岐点 = 固定販売管理費 / 貢献利益率（財務費用は含まない）
- 商品別配賦後利益 = 貢献利益 − 販売数量比で配賦した固定販売管理費・支払金利
- 月末在庫数量 = 月初在庫数量 + 生産数 − 販売数

単価に入力した費用は変動費とみなす。固定人件費・製造固定費等は二重計上を避ける運用ルールが必要。
在庫評価（移動平均・先入先出等）、減損、棚卸差異、税金、資金収支、売掛/買掛は対象外。
配賦後利益が赤字であっても、直ちに製造中止とは判断できない。
実績未入力時や月次費用未入力時は画面上に未入力として表示する。会計帳簿や決算書の代替ではない。

## 保存・更新

PostgreSQL は Docker named volume `db-data` にデータを保存します。
バックアップは OMV の保護された保存領域へ（下例は現在のディレクトリ。アクセス権に注意）。

```sh
umask 077
docker compose exec -T db pg_dump -U genka -d genka -Fc > genka-backup.dump
```

更新時は DB バックアップ後に git pull / docker compose up -d --build。
`docker compose down -v` はデータを削除するため実運用では実行しないこと。
復元は検証環境で手順確認・リハーサルを行ってから実施してください。

## 開発・テスト

本番構成: FastAPI + PostgreSQL 16 + HTML/CSS/JavaScript（外部CDNなし）。
Nodeのビルド工程は不要。ローカルのテストだけはSQLiteで実施可能。

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt httpx
python -m unittest discover -s tests -v
GENKA_PASSWORD=local-only-long-password uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 次期開発

1. Excel取込テンプレートと既存3資料の項目マッピング・異常値検証
2. 月次会計データと製造実績の分離、在庫金額・変動/固定費分類
3. 月次推移、予実比較、価格・数量・原価の感応度分析、年次決算への集約
4. ロール別の認可、監査ログ、データ移行・バックアップ復元検証
5. OMV実機検証後、必要に応じ AI分析と複数企業分離

### 制約

v0.1は単一企業・管理者1人、整数円・数量での試行版。Excel自動取込、正式な財務会計、税計算、個別ユーザー、監査ログ、DBマイグレーション運用、インターネット公開の安全性は未完成。ローカルでのテストと Docker 実機の動作確認は別です。
