{{ config(materialized='view', schema='gold') }}

select
  date_trunc('hour', ts) as hour_ts,
  route,
  count(*) filter (where status >= 500) as errors_5xx,
  count(*) as total,
  (count(*) filter (where status >= 500))::float / nullif(count(*), 0) as error_rate_5xx
from {{ ref('requests') }}
group by 1, 2
