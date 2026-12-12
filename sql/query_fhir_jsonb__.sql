SELECT
    resource_id,
    payload -> 'code' -> 'coding' -> 0 ->> 'system' AS code_system,
    payload -> 'code' -> 'coding' -> 0 ->> 'code'   AS code,
    payload -> 'code' -> 'coding' -> 0 ->> 'display' AS label
FROM raw_fhir_resources
WHERE resource_type = 'Observation'
LIMIT 20;
