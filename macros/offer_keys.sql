{# Text reduced to what identifies it: lower case, no accents, any run of
   punctuation as one space. "E. Leclerc" and "E.Leclerc" give the same key. #}
{% macro text_key(column) -%}
    trim(regexp_replace(lower(strip_accents({{ column }})), '[^a-z0-9]+', ' ', 'g'))
{%- endmacro %}

{# Job title without what varies from one job board to the next for the same
   offer: gender marks ("H/F", "(F/H/X)") and a leading "CDI -" or "CDD -".
   Only the key loses them: the displayed title keeps its original wording. #}
{% macro title_key(column) -%}
    {{ text_key(
        "regexp_replace(regexp_replace(" ~ column ~ ", '^\s*(cdi|cdd)\s*[-–]\s*', '', 'i'), '\(?\\b[hfmx]\s*/\s*[hfmx](\s*/\s*[a-z])?\\b\)?', ' ', 'gi')"
    ) }}
{%- endmacro %}

{# City without what each source adds: "Paris (75)", "Paris 13e - 75",
   "75 - Paris 13e Arrondissement", "Ville de Paris" and "Paris et périphérie"
   all give "paris". #}
{% macro city_key(column) -%}
    trim(regexp_replace(
        {{ text_key(
            "regexp_replace(" ~ column ~ ", '(^\d\w{1,2}\s+-\s+|\s*\(\w{2,3}\)|\s+-\s+\w{2,3}$|\s+\d{1,2}(er|e)(\s+arrondissement)?)', '', 'gi')"
        ) }},
        '^ville de | et peripherie$', '', 'g'))
{%- endmacro %}
