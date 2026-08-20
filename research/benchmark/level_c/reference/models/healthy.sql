select id, value from {{ source('benchmark_source', 'input_rows') }}
