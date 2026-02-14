{{ config(materialized='view', schema='gold') }}

select
  date_trunc('hour', ts) as hour_ts,
  route,
  percentile_cont(0.95) within group (order by latency_ms) as p95_latency_ms
from {{ ref('requests') }}
where latency_ms is not null
group by 1, 2
