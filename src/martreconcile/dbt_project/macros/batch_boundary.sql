{% macro batch_boundary() -%}
    {{ var('batch_sequence', 0) | int }}
{%- endmacro %}
