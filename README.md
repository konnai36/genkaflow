# GenkaFlow

原価計算シミュレーションシステム／製造業向け統合経営管理システム。v0.2.0（試行版）

## できること

- 商品マスター（商品コード、商品名、初期在庫数量）
- 月次生産・販売数、販売単価、5種類の製造原価、変動販売費
- 月次の固定販売管理費・支払金利
- 売上・貢献利益・営業利益・税引前利益の管理会計試算
- 商品別採算と販売数量ベースの固定費/金利配賦
- 営業損益分岐点、月次在庫数量、CSV出力
- 経営ダッシュボード：12か月推移、商品別貢献利益、対前月比較
- 経営月報：A4縦・1ページのPDF直接出力、月次推移CSV
- シミュレーション：販売単価、数量、製造単価、変動販売費、固定販管費、金利の変化を試算
- 空のDBに架空サンプルを投入（実在企業の原本を同梱しない）

## OMV / Docker Compose

Docker Engine と Docker Compose v2 がある OMV サーバーで実行します。
リポジトリのルートで次を実行します。既存の .env がある場合は上書きしないこと。

```sh
git clone https://github.com/konnai36/genkaflow.git /srv/genkaflow
cd /srv/genkaflow
umask 077
if [ ! -f .env ]; then
  printf 'GENKA_USER=admin\nGENKA_PASSWORD=\nPOSTGRES_PASSWORD=%s\nGENKA_BIND=127.0.0.1\nGENKA_PORT=8085\n' "$(openssl rand -hex 24)" > .env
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

ブラウザで http://localhost:8085/ を開きます。初期ユーザー名は `admin` で、パスワード欄は空欄のままログインします。
パスワードを変更するには、`.env` の `GENKA_PASSWORD=` に任意のパスワードを設定し、`docker compose up -d web` で反映します。最小文字数の制限はありません。
LANやトンネル経由で利用する場合は、先にパスワードを設定してください。
LANで直接使う場合は、TLS終端とファイアウォールを設定してください。HTTP Basic認証はHTTPSなしでは安全でないため、インターネットに直接公開しないこと。Cloudflare Tunnel を使う場合は認証済み利用者限定の Access ポリシーを設定し、HTTPS経由でのみ接続してください。企業データの公開や複数会社での運用はまだ不可です。

公開リポジトリには実在企業のExcel、データのCSV、バックアップ、.envをコミットしないでください。

## 初回利用

データのない状態で起動します。まず架空サンプルで画面を確認できます。
実データで始める場合は商品、月次生産・販売実績、月次経費の順に手動登録してください。
サンプル投入は空のDBでのみ可能です。検証用DBを本番に流用しないでください。

## 経営分析・レポート

- **ダッシュボード**：対象月のKPI、12か月の売上・営業利益、商品別貢献利益を表示。未入力月を0円に置き換えない。
- **シミュレーション**：対象月の実績を基準として全商品または特定商品を選び、6つの価格・数量・費用条件を変更する。固定販管費と金利は常に全社の費用として扱う。基準値との差額、利益率、損益分岐点を比較し、供給不足数量も表示する。生産数量は自動変更しない。価格の変更による需要変化などは自動予測せず、入力された販売数量で試算する。実績データは書き換えない。
- **経営レポート**：画面の「経営レポート」から対象月を確認し「A4 PDF出力」で日本語のA4縦1枚のPDFをダウンロード。売上・利益、前月比、損益分岐点、6か月推移、主要商品、検討事項を掲載。商品明細・長期推移は画面やCSVで確認する。利益指標は管理会計試算であり、法定決算書ではない。
- 閲覧用API（要認証）：`GET /api/trend`、`GET /api/trend/export`、`GET /api/simulation`、`GET /api/report/pdf`。v0.2ではDBスキーマを変更しない。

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

更新時は DB バックアップ後、次を実行してください。

```sh
cd /srv/genkaflow
git pull --ff-only && docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8085/healthz
```

既存の名前付きDBボリュームと .env はそのまま利用します。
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
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

## 次期開発

1. Excel取込テンプレートと既存3資料の項目マッピング・異常値検証
2. 月次会計データと製造実績の分離、在庫金額・変動/固定費分類
3. 予実比較、試算シナリオの保存、年次決算への集約
4. ロール別の認可、監査ログ、データ移行・バックアップ復元検証
5. OMV実機検証後、必要に応じ AI分析と複数企業分離

### 制約

v0.2は単一企業・管理者1人、整数円・数量での試行版。Excel自動取込、正式な財務会計、税計算、個別ユーザー、監査ログ、DBマイグレーション運用、インターネット公開の安全性は未完成。ローカルでのテストと Docker 実機の動作確認は別です。

## 開発・本番リリース運用

OMVの初回セットアップは管理者権限で実行します。

```sh
sudo bash setup-production.sh
```

スクリプトはTCP/8085の競合をdocker psとssで確認し、.envを作成してsystemd timerを設定します。OMVは2分ごとにmainをpullし、更新前にPostgreSQLのcustom-formatバックアップを作成・一覧検証してから再ビルドします。flockでデプロイを排他します。ヘルスチェック失敗時はアプリrevisionを戻します。DBは自動復元しません。非互換なDB変更で失敗した場合は手動復旧が必要です。

バックアップは `/srv/genkaflow-backups` に保存し30日を超えたファイルを削除します。保護された別媒体への複製と復元リハーサルを運用してください。復元ではDB停止中にデータ損失範囲を確認します。

Codex Cloud / Dev Containerは `.devcontainer/devcontainer.json` と `compose.dev.yaml` を利用します。開発DBとvolumeは本番から分離し、架空の認証情報を使います。実企業データ、.env、本番DBバックアップを開発環境へ複製しないでください。

GitHub ActionsはPRとmainへのpushでテストします。PRブランチは本番へ反映されません。CI成功後にOMVがmainをpullします。

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt httpx
python -m unittest discover -s tests -v
```

DBスキーマの初期バージョン記録は `migrations/001_initial_schema.sql` です。後続変更は順序付きSQL migrationとして追加し、破壊的変更の自動復元を避けます。

### レビュー後のデプロイ確認

OMVのヘルスチェックは `docker compose port web 8000` から公開ポートを解決します。.envの `GENKA_PORT` を変更した場合もComposeの実効設定を使います。pull対象SHAのGitHub Actions check-run `test` が成功するまで更新しません。CIが実行中なら次回のtimer確認へ延期し、失敗時はデプロイしません。

## 開発版 P0（#1 / #2、未リリース）

既存会社 DEFAULT は public のままです。起動時に 002_directory.sql と app/db.py を同じ PostgreSQL トランザクションで適用します。新会社は gf_会社コード（小文字）専用スキーマです。接続ごとに search_path を限定します。DB接続ユーザーは共有で、直接SQLを実行できる管理者は全社を扱えます。SQLiteはテスト専用で会社ごとに別ファイルです。

GENKA_PASSWORD に強い非空パスワードを設定してから「会社切替・マスター管理」を開きます。環境管理者のみ全社切替・会社登録・ユーザー管理が可能です。空欄の旧設定は既存会社の入力者相当に限定します。新規の会社コードは英大文字・数字・下線32字まで。利用者は1社所属で、入力者は商品・事業・月次を変更可能、閲覧者と検証者は参照可能。無効化は履歴を残します。商品対応は現行区分です。

Cloudのテストでは上記 unittest に加え、使い捨ての PostgreSQL 16 コンテナ（ローカル5432、ユーザー genka、DB_PASSWORD にテストパスワードを設定）に対し bash scripts/rehearsal.sh コンテナ名 を実行します。架空3社、各2事業、2022〜2025年月次を投入します。毎回別DBで旧3表の内容、移行2回、移行後復元、移行前復元を照合します。

本番では事前に書込を停止し pg_dump -Fc を別媒体に保管、別DBへ pg_restore -e で復元検証し、件数・金額を照合します。旧版は新会社の認可に非対応です。障害時は書込停止を維持し、現状も保全、移行前バックアップを新しいDBへ復元し旧版と組にして接続先を切替、healthz・認証・帳票を確認します。バックアップ以後の更新は失われるため差分救済と承認が必要です。自動の旧版切戻しだけでは不十分です。OMV未検証、現行timerのまま本番適用しないでください。
