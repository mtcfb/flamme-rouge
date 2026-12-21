# Target Architecture on AWS

Design only; the MVP runs entirely in Docker Compose. Referenced from [DESIGN.md §2.5](../DESIGN.md#25-scale-and-evolution-design-only-not-an-mvp-requirement). All targets and numbers below are **proposals to confirm with organisers**, not measured values.

## Overview

```mermaid
flowchart TD
  U[Viewers and officials] --> R53[Route 53] --> CF[CloudFront + AWS WAF]
  CF -- static --> S3[(S3: web app)]
  CF -- /api, versioned results --> ALB
  subgraph VPC[VPC: one region, two Availability Zones]
    ALB[Load balancer, in both AZs]
    subgraph APP[ECS Fargate tasks, spread over AZ a and AZ b]
      API[API service]
      SSE[SSE tier]
      WT[Timing workers]
      WG[GPS workers]
    end
    subgraph AZA[AZ a]
      DBW[(RDS writer)]
      RDA[(Redis primary)]
    end
    subgraph AZB[AZ b]
      DBS[(RDS standby)]
      DBR[(Read replica)]
      RDB[(Redis replica)]
    end
    IDB[(Timestream for InfluxDB: recent positions)]
  end
  ALB --> API
  ALB --> SSE
  API --> DBW
  API -. public versioned reads .-> DBR
  API -- publish --> RDA -- subscribe --> SSE
  DBW -. synchronous .-> DBS
  DBW -. asynchronous .-> DBR
  RDA -.-> RDB
  TIM[Timing system] --> KT[Kinesis: timing stream] --> WT --> DBW
  GPS[Bike GPS] --> KG[Kinesis: GPS stream] --> WG --> IDB
  KG --> FH[Firehose] --> S3A[(S3: position archive)]
  DBW -. backups copied .-> DR[(Second region: backup copies)]
  API -. staff tokens .-> COG[Cognito]
```

The same architecture with AWS icons, drawn in Eraser from the [source at the end of this page](#eraser-source) (diagram as code):

![Target architecture on AWS, drawn in Eraser: viewers and officials reach CloudFront through Route 53 and AWS WAF; an Application Load Balancer sends API and live-stream traffic to tasks in two Availability Zones; the database, Redis, workers, Kinesis streams and backups sit behind them.](img/aws-infra-eraser.png)

Every service runs tasks in both Availability Zones, so losing one AZ halves capacity but stops nothing. The database and Redis each have a primary in AZ a and a copy in AZ b. Timing workers write results through the same ingest transaction as the API.

## Why each piece

| Piece | Role | Note |
|---|---|---|
| CloudFront | Serves the web app and caches versioned results | A `?version=` read never changes and is cached long; the "latest version" pointer has a 1–2 s TTL |
| AWS WAF | Filters requests at CloudFront, before they reach the VPC | Managed rule sets, plus rate limits on sign-in and staff endpoints. Cloudflare could replace both CloudFront and WAF |
| ALB + ECS Fargate | API, SSE tier and workers scale independently, in two AZs | The SSE tier scales on open connections. The ALB accepts traffic only from CloudFront, so the WAF cannot be bypassed |
| RDS PostgreSQL | Source of truth for results | See *Availability and recovery*: Multi-AZ, a read replica and backups each solve a different problem |
| ElastiCache Redis | Notification bus between API and SSE tasks | Carries only "stage X has version N". Never holds a result |
| Kinesis, two streams | Timing feed and GPS feed, kept apart | A GPS burst can never delay an official result |
| Timestream for InfluxDB | Recent GPS positions for the race-situation worker and replay | Replaces Timestream for LiveAnalytics, which is closed to new customers since 20 June 2025 ([AWS notice](https://docs.aws.amazon.com/timestream/latest/developerguide/AmazonTimestreamForLiveAnalytics-availability-change.html)) |
| Firehose + S3 | Long-term archive of raw positions | Cheaper than keeping everything in InfluxDB; InfluxDB keeps about 30 days |
| Cognito | Staff identity (OIDC) | Takes over sign-in and token issuing from the MVP's auth service, which keeps verifying tokens and checking roles |

## Availability and recovery

Three different needs, three different answers:

| Need | Answer | What it does not do |
|---|---|---|
| The writer or a whole AZ fails | **RDS Multi-AZ**: a synchronous standby in the other AZ, managed failover | Does not add read capacity |
| More read capacity for public reads that miss the CDN | **Read replica** (asynchronous) | Not a failover target in this design; may lag by seconds |
| A region fails, or data is damaged | **Automated backups with point-in-time recovery, copied to a second region** ([cross-Region backup replication](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_ReplicateBackups.html)) | Not instant: the stack is rebuilt in the second region |

**Reads that could be stale.** Staff screens and every write read the writer. Only public, versioned reads go to the replica; if the replica does not have that version yet, the API reads it from the writer. So replica lag can delay a page, never show a wrong result.

**Recovery targets (proposals):**

| Failure | RPO (data that may be lost) | RTO (time to service) |
|---|---|---|
| One instance or one AZ | 0: the standby is synchronous | A few minutes: the managed failover plus reconnects |
| Damaged data (bad deploy, wrong bulk correction) | Back to any second in the backup window | About 1 hour: restore to a point in time, check, switch |
| A whole region | Minutes: the age of the last copied backup | A few hours: restore in the second region, redeploy from infrastructure code |

**Why not a second live region.** 500,000 viewers is a read problem the CDN solves; it does not justify running two regions. The decision depends on what a lost race day costs the organiser. If one is lost, the race office can still publish the official bulletin on paper, as today, and enter it afterwards. If organisers say that is not acceptable, a warm standby region is the next step.

**Validation.** A restore drill before each racing season and after any change to the database setup: restore to a point in time, run the result checks against the last bulletins, and time it.

## Behaviour when a part fails

| Part | What happens | Why results are safe |
|---|---|---|
| **Redis** | Recording and publishing continue: a result is committed in PostgreSQL before any message is sent. Open pages miss the message and fall back to polling the latest version every few seconds | PostgreSQL is the only source of results; Redis carries only notifications |
| **An SSE connection drops** | The browser reconnects; on every (re)connect it first fetches the latest public version, then listens | A missed message never matters, because the page always asks for the latest version |
| **A message is missed but the connection stayed up** | Each message carries the version number; a page that sees a jump in numbers refetches | Same as above |
| **A Kinesis record is read twice** | Each timing record carries the timing system's own id; the ingest transaction ignores an id it has already stored for that stage | Unique constraint on (stage, source id) |
| **A worker stops** | Another task takes over its shard from the last checkpoint (Kinesis Client Library), so some records are read again: see the line above | Duplicates are ignored |
| **A record cannot be processed** | After 3 tries it goes to a dead-letter queue (SQS) and raises an alarm; the timekeeper can enter it by hand | Nothing is lost silently |
| **GPS traffic spikes** | Only the GPS stream and its workers slow down; the race situation shows its age | Timing has its own stream and workers |

## What we watch on race day

CloudWatch metrics, logs and alarms; traces with OpenTelemetry. Alarm thresholds are first guesses.

| Metric | Why it matters | Alarm when |
|---|---|---|
| Minutes from last finisher to official | The value of the product | Over 30 minutes (reported, not paged) |
| Time of one ingest transaction (calculate + commit) | Speed of the race desk | p95 over 1 s |
| Open SSE connections, and message delay | Live viewers' experience | Delay over 5 s |
| Kinesis consumer lag (timing, GPS) | Freshness of feeds | Timing over 5 s; GPS over 30 s |
| Read replica lag | Freshness of public reads that miss the CDN | Over 10 s |
| Failed records, retries, dead-letter queue depth | Operational health | Any record in the dead-letter queue |
| CDN hit ratio on versioned reads | Whether the scale design works | Under 95 % |

## Cost drivers and assumptions

No price list: these are the assumptions that drive cost, to be checked with real traffic.

| Assumption | Small race | Grand Tour (hypothetical) |
|---|---|---|
| Peak viewers / open SSE connections | 2,000 / 500 | 500,000 / 100,000 |
| CDN hit ratio on versioned reads | 95 % | 99 % or more |
| "Latest version" refresh | 5 s | 1–2 s TTL |
| GPS positions | None, or one race | 176 riders × 1 per second; 30 days in InfluxDB, then S3 |
| Footprint | One task per tier, smallest Multi-AZ database, no Kinesis | Several SSE tasks, larger database plus replica, Kinesis, InfluxDB |

**Largest costs at Grand Tour scale:** CloudFront data transfer, SSE tasks (they scale with open connections), the Multi-AZ database, Kinesis shards and the InfluxDB instance. **At small-race scale** the fixed costs dominate (Multi-AZ database, load balancer), which is why a small race can also run on a single server, as the MVP does.

## Eraser source

The picture in the overview was generated from this source: paste it into an Eraser *cloud architecture* diagram for the version with AWS icons, and export it as `docs/img/aws-infra-eraser.png`.

```
Viewers [icon: users]
Officials [icon: user]
Route 53 [icon: aws-route-53]
AWS WAF [icon: aws-waf]
CloudFront [icon: aws-cloudfront]
Web app bucket [icon: aws-s3]
Cognito [icon: aws-cognito]
Timing system [icon: radio]
Bike GPS [icon: radio]
Kinesis timing stream [icon: aws-kinesis]
Kinesis GPS stream [icon: aws-kinesis]
Firehose [icon: aws-kinesis-firehose]
Position archive [icon: aws-s3]
Second region backups [icon: aws-backup]

VPC [icon: aws-vpc] {
  ALB [icon: aws-elastic-load-balancing]
  AZ a [icon: aws-availability-zone] {
    API task a [icon: aws-fargate]
    SSE task a [icon: aws-fargate]
    Worker a [icon: aws-fargate]
    RDS writer [icon: aws-rds]
    Redis primary [icon: aws-elasticache]
  }
  AZ b [icon: aws-availability-zone] {
    API task b [icon: aws-fargate]
    SSE task b [icon: aws-fargate]
    Worker b [icon: aws-fargate]
    RDS standby [icon: aws-rds]
    Read replica [icon: aws-rds]
    Redis replica [icon: aws-elasticache]
  }
  Timestream for InfluxDB [icon: aws-timestream]
}

Viewers > Route 53
Officials > Route 53
Route 53 > CloudFront
AWS WAF -- CloudFront: filters requests
CloudFront > Web app bucket: static
CloudFront > ALB: /api, versioned results
ALB > API task a, API task b, SSE task a, SSE task b
RDS writer > RDS standby: synchronous
RDS writer > Read replica: asynchronous
RDS writer > Second region backups: copied backups
Redis primary > Redis replica
Timing system > Kinesis timing stream > Worker a
Bike GPS > Kinesis GPS stream > Worker b
Kinesis GPS stream > Firehose > Position archive
Worker b > Timestream for InfluxDB
Cognito -- API task a: staff tokens
```
