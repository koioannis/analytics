{{ config(materialized='view', schema='silver') }}

select
  (payload->>'request_id')                    as request_id,
  (payload->>'tenant_id')                     as tenant_id,
  (payload->>'user_id')                       as user_id,
  (payload->>'route')                         as route,
  (payload->>'method')                        as method,
  nullif(payload->>'status', '')::int         as status,
  nullif(payload->>'latency_ms', '')::float   as latency_ms,
  nullif(payload->>'request_bytes', '')::int  as request_bytes,
  nullif(payload->>'response_bytes', '')::int as response_bytes,
  (payload->>'app')                           as app,
  (payload->>'env')                           as env,
  (payload->>'ts')::timestamptz               as ts,
  partition_year,
  partition_month,
  partition_day,
  partition_hour,
  source_file,
  line_no
from {{ source('bronze', 'request_events') }}
where payload ? 'ts'
