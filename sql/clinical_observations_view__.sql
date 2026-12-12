WITH ranked_obs AS (
    SELECT
        o.obs_id,
        o.patient_pseudo_id,
        CAST(NULLIF(o.effective_dt, '') AS TIMESTAMP) AS obs_timestamp,
        COALESCE(o.test_name, o.loinc_code, 'Unknown Test') AS test_label,
        o.code_system,
        o.value_num,
        o.unit,
        ROW_NUMBER() OVER (
            PARTITION BY o.patient_pseudo_id, o.loinc_code
            ORDER BY o.effective_dt DESC NULLS LAST
        ) AS recency_rank
    FROM observations o
)
SELECT
    r.obs_id,
    r.patient_pseudo_id,
    p.gender,
    p.birth_year,
    r.obs_timestamp,
    r.test_label,
    r.code_system,
    r.value_num,
    r.unit,
    CASE WHEN r.recency_rank = 1 THEN TRUE ELSE FALSE END AS is_latest_measurement
FROM ranked_obs r
LEFT JOIN patients p
    ON r.patient_pseudo_id = p.patient_pseudo_id;
