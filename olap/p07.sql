-- MySQL 8.4. Unset session variables (NULL) select the full warehouse.
-- Example: SET @p07_year=2004, @p07_type='Car', @p07_age='36 - 45';
WITH base AS (
    SELECT f.involvement_count AS n, y.year AS yr, d.age_band_of_driver AS age_band,
           d.sex_of_driver AS sex, v.vehicle_type AS kind, v.make, v.model,
           f.age_of_vehicle AS vehicle_age, f.type_unmapped,
           CASE WHEN v.engine_cc IS NULL THEN ''
                WHEN v.engine_cc <= 1000 THEN '1-1000'
                WHEN v.engine_cc <= 2000 THEN '1001-2000' ELSE '2001+' END AS cc,
           c.skidding_and_overturning AS skid, c.first_point_of_impact AS point_label,
           m.vehicle_manoeuvre AS action_label, j.journey_purpose_of_driver AS purpose,
           l.junction_location AS location_label
    FROM projectgroup14_dw.Fact_Vehicle_Involvement f
    JOIN projectgroup14_dw.Dim_Year y USING (year_key)
    JOIN projectgroup14_dw.Dim_Driver d USING (driver_key)
    JOIN projectgroup14_dw.Dim_Vehicle v USING (vehicle_key)
    JOIN projectgroup14_dw.Dim_Collision c USING (collision_key)
    JOIN projectgroup14_dw.Dim_Journey j USING (journey_key)
    JOIN projectgroup14_dw.Dim_Manoeuvre m USING (manoeuvre_key)
    JOIN projectgroup14_dw.Dim_Junction l USING (junction_key)
    WHERE (@p07_year IS NULL OR y.year = @p07_year)
      AND (@p07_type IS NULL OR v.vehicle_type = @p07_type)
      AND (@p07_age IS NULL OR d.age_band_of_driver = @p07_age)
    -- Prevent CTE merging so MySQL joins the seven dimensions only once.
    LIMIT 18446744073709551615
),
impacts AS (
    SELECT * FROM base WHERE point_label IN ('Front','Back','Offside','Nearside')
),
annual AS (
    SELECT yr, SUM(n) AS qty FROM base GROUP BY yr
),
brands AS (
    SELECT GROUPING(make) AS overall, GROUPING(model) AS subtotal, make, model, SUM(n) AS qty
    FROM base GROUP BY make, model WITH ROLLUP
),
cells (code, parent_label, item, qty, eligible) AS (
    SELECT 'BQ02', '', age_band, SUM(n), 1 FROM base GROUP BY age_band
    UNION ALL SELECT 'BQ03', '', sex, SUM(n), 0 FROM base GROUP BY sex
    UNION ALL SELECT 'BQ04', '', kind, SUM(n), 1-MAX(type_unmapped) FROM base GROUP BY kind
    UNION ALL SELECT 'BQ05', '', make, qty, 1 FROM brands WHERE subtotal=1 AND overall=0
    UNION ALL SELECT 'MODEL', make, model, qty, 0 FROM brands WHERE subtotal=0
    UNION ALL SELECT 'BQ06', '', CAST(vehicle_age AS CHAR), SUM(n), 0 FROM base GROUP BY vehicle_age
    UNION ALL SELECT 'BQ08', '', action_label, SUM(n), 1 FROM impacts GROUP BY action_label
    UNION ALL SELECT 'BQ09', '', point_label, SUM(n), 1 FROM impacts GROUP BY point_label
    UNION ALL SELECT 'BQ10', kind, skid, SUM(n), 0 FROM base GROUP BY kind, skid
    UNION ALL SELECT 'BQ11', age_band, purpose, SUM(n), 0 FROM base GROUP BY age_band, purpose
    UNION ALL SELECT 'BQ12', location_label, action_label, SUM(n), 0 FROM base GROUP BY location_label, action_label
    UNION ALL SELECT 'IMPACT', '', point_label, SUM(n), 0 FROM base GROUP BY point_label
),
metrics (code, parent_label, item, qty, denominator, group_rows, position_no, annual_delta) AS (
    SELECT code, parent_label, item, qty, SUM(qty) OVER w, NULL,
           CASE WHEN eligible AND item IS NOT NULL THEN
               RANK() OVER (PARTITION BY code, parent_label, eligible, item IS NULL ORDER BY qty DESC)
           END, NULL
    FROM cells
    WINDOW w AS (PARTITION BY code, parent_label)
    UNION ALL
    SELECT 'BQ01', '', CAST(a.yr AS CHAR), a.qty, NULL, NULL, NULL,
           CAST(a.qty AS SIGNED) - CAST(b.qty AS SIGNED)
    FROM annual a LEFT JOIN annual b ON b.yr = a.yr - 1
    UNION ALL
    SELECT 'BQ07', '', cc,
           SUM(CASE WHEN skid IN ('Skidded','Skidded and overturned') THEN n ELSE 0 END),
           SUM(CASE WHEN skid IN ('None','Skidded','Skidded and overturned','Overturned',
                                  'Jackknifed','Jackknifed and overturned') THEN n ELSE 0 END),
           SUM(n), NULL, NULL
    FROM base GROUP BY cc
    UNION ALL
    SELECT 'TOTAL', '', '', COALESCE(MAX(qty),0), NULL, NULL, NULL, NULL
    FROM brands WHERE overall=1
)
SELECT code, COALESCE(parent_label,'') AS parent_label, COALESCE(item,'') AS item,
       qty, denominator, group_rows, position_no, annual_delta,
       CASE WHEN code='BQ07' AND item='' THEN NULL
            ELSE ROUND(100.000000 * qty / NULLIF(denominator,0),2) END AS pct
FROM metrics
ORDER BY code, parent_label, position_no, qty DESC, item;
