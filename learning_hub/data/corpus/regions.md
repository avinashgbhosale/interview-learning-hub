# Regions and data residency

## Available regions

Aurora Cloud runs in five regions: Mumbai, Frankfurt, Virginia, Singapore and Sao Paulo. Each region has three availability zones.

## Choosing a region

A project's region is chosen when it is created and cannot be changed later. To move, create a new project in the target region and use the migration tool, which copies data at roughly 200 GB per hour.

## Data residency

Customer data stays inside the project's region. Backups are stored in the same region, in a different availability zone. Cross-region replication is an Enterprise feature and must be enabled explicitly.

## Latency

Requests are routed to the nearest edge location and then to the project's region. Typical added latency between Mumbai and Singapore is 60 milliseconds.

## Failover

Within a region, a database fails over to a standby in another zone in under 30 seconds. Cross-region failover is manual and takes about 15 minutes.
