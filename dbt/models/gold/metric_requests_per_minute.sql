{{ config(materialized='view', schema='gold') }}

select
  date_trunc('minute', ts) as minute_ts,
  count(*) as request_count
from {{ ref('requests') }}
group by 1
