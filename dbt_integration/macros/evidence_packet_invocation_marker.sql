{% macro evidence_packet_invocation_marker(results) %}
  {#
    Optional adapter-side marker, not the packet collector.
    Customize the target relation before use.
  #}
  {% set succeeded = results | selectattr("status", "equalto", "success") | list | length %}
  {% set failed = results | rejectattr("status", "equalto", "success") | list | length %}

  insert into operational_intelligence.dbt_invocation_marker (
      invocation_id,
      run_started_at,
      completed_at,
      succeeded_count,
      non_success_count
  )
  values (
      '{{ invocation_id }}',
      '{{ run_started_at }}',
      current_timestamp,
      {{ succeeded }},
      {{ failed }}
  )
{% endmacro %}
