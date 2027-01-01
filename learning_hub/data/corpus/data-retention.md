# Data retention and backups

## Backups

Databases are backed up automatically every 6 hours. Team accounts keep backups for 7 days and Enterprise accounts keep them for 35 days. Starter projects are backed up once a day and keep 2 days of backups.

## Point-in-time recovery

Enterprise databases support point-in-time recovery to any second within the last 7 days. Restoring creates a new database instance and never overwrites the original.

## Deleted data

Deleted projects go to a trash area for 14 days and can be restored by an account owner. After 14 days the project and its backups are permanently erased within a further 7 days.

## Logs

Application logs are kept for 30 days on the Team plan and 90 days on the Enterprise plan. Logs can be streamed to an external bucket for longer retention.

## Data export

Customers can export all project data at any time in Parquet or CSV format. Exports larger than 50 GB are split into multiple files.
