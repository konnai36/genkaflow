# GenkaFlow 開発ガイド

- OMV / Docker Compose / PostgreSQL を本番構成として維持する。
- ユーザーのアップロードした元のExcelや実在企業のデータ、認証情報をコミットしない。
- 原価計算の式は app/calculations.py に集約し、変更時にテストを追加する。
- 貢献利益、固定費配賦後利益と会計上の利益を明確に区別する。
- データを失うDocker操作、既存DBへの破壊的変更、外部公開は勝手に行わない。
- UIは青基調、明瞭な日本語、レスポンシブかつ業務用として簡潔に。
- 変更後はテスト・READMEの更新を行う。実環境未検証の事項は明示する。

- 開発用PostgreSQLとサンプルデータは本番と別のCompose project/volumeを使う。実企業データ、認証情報、本番バックアップをクラウド開発環境へ複製しない。
- DB変更は migrations/ に順序付きSQLを追加し、既存データへの適用と後方互換性を確認する。破壊的変更を自動復元で隠さない。
- mainのCI成功後、OMVのsystemd timerがpullデプロイする。デプロイはflockで排他し、更新前にバックアップを作成・検証する。
- 本番初回セットアップは setup-production.sh を使用する。ホスト公開ポート決定前に docker ps と ss でTCP/UDPとバインド先の競合を確認する。
- テスト・README・migration・復旧手順の更新をPRで確認し、OMV実機未検証項目は明示する。
- 会社データの操作は認可後の connect() を使用し、共有台帳の参照に限り directory=True を指定する。PR検証中はmainへのマージ・本番反映を行わない。
