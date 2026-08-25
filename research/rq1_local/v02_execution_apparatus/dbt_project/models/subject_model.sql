{% set mode = var('fixture_mode', 'nominal') %}
{% if mode == 'invalid_sql' %}
select record_id, required_value from from {{ source('subject_source', 'observations') }}
{% elif mode == 'timeout' %}
select record_id, required_value from {{ source('subject_source', 'observations') }} cross join lateral (select pg_sleep(2)) delay
{% elif mode == 'numeric_error' %}
select record_id, required_value / 0 as required_value from {{ source('subject_source', 'observations') }}
{% else %}
select record_id, required_value from {{ source('subject_source', 'observations') }}
{% endif %}
