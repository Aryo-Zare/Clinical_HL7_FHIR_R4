SELECT
    p.gender,
    COUNT(DISTINCT p.patient_pseudo_id) AS total_patients,
    COUNT(o.obs_id) AS total_observations,
    COUNT(DISTINCT CASE WHEN o.obs_id IS NOT NULL THEN p.patient_pseudo_id END) AS patients_with_labs
FROM patients p
LEFT JOIN observations o
    ON p.patient_pseudo_id = o.patient_pseudo_id
GROUP BY p.gender
ORDER BY total_patients DESC;
