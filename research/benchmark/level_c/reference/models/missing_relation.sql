select * from {{ source('benchmark_source', 'intentionally_absent') }}
