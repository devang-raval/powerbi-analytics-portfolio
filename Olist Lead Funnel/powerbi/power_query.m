// Olist Lead Funnel - Power Query (M)


// Parameter: DataFolder   (Manage Parameters > New, type Text)
// Point it at the repo's data/processed folder, ending with a backslash.
"C:\PowerBI Portfolio\Olist Lead Funnel\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


// Function: fnLoadCsv   (reused by every table below)
// Reads a UTF-8 CSV, promotes headers and applies types with en-US
// culture so dates parse the same on any regional setting (IN, AE, US).
(fileName as text, columnTypes as list) as table =>
let
    Source   = Csv.Document(
                   File.Contents(DataFolder & fileName),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    // Empty strings become null before typing so numeric columns don't error
    Blanks   = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed    = Table.TransformColumnTypes(Blanks, columnTypes, "en-US")
in
    Typed


// fact_lead   (one row per marketing-qualified lead)
let
    Source = fnLoadCsv("fact_lead.csv", {
        {"mql_id", type text}, {"first_contact_date", type date}, {"cohort_month", type date},
        {"origin_name", type text}, {"landing_page", type text}, {"contact_weekday", type text},
        {"is_valid_cohort", type logical}, {"is_won", type logical}, {"won_date", type date},
        {"days_to_close", Int64.Type}, {"close_speed", type text}, {"lead_score", type number},
        {"lead_tier", type text}, {"lead_status", type text}, {"seller_id", type text},
        {"sdr", type text}, {"sr", type text}, {"business_segment", type text}, {"lead_type", type text},
        {"business_type", type text}, {"behaviour_primary", type text}, {"has_date_anomaly", type logical},
        {"value_tier", type text}, {"has_full_window", type logical}, {"gmv_90d", Currency.Type},
        {"orders_90d", Int64.Type}, {"days_to_first_sale", Int64.Type}}),
    // Sort keys so tiers and speed buckets never display alphabetically
    TierSort  = Table.AddColumn(Source, "lead_tier_sort", each
                    if [lead_tier] = "Hot" then 1 else if [lead_tier] = "Warm" then 2
                    else if [lead_tier] = "Cold" then 3 else 4, Int64.Type),
    ValueSort = Table.AddColumn(TierSort, "value_tier_sort", each
                    if [value_tier] = "High" then 1 else if [value_tier] = "Mid" then 2
                    else if [value_tier] = "Low" then 3 else if [value_tier] = "Dormant" then 4
                    else if [value_tier] = "Too new to rate" then 5 else null, Int64.Type)
in
    ValueSort


// fact_seller_sales   (one row per order item sold by a won seller)
let
    Source = fnLoadCsv("fact_seller_sales.csv", {
        {"order_id", type text}, {"order_item_id", Int64.Type}, {"seller_id", type text},
        {"order_date", type date}, {"order_status", type text}, {"item_price", Currency.Type},
        {"freight", Currency.Type}, {"is_revenue", type logical}, {"days_since_won", Int64.Type},
        {"in_first_90d", type logical}})
in
    Source


// dim_origin
let
    Source = fnLoadCsv("dim_origin.csv", {
        {"origin_name", type text}, {"channel_group", type text},
        {"leads_all_time", Int64.Type}, {"origin_sort", Int64.Type}})
in
    Source


// dim_landing_page
let
    Source = fnLoadCsv("dim_landing_page.csv", {
        {"landing_page", type text}, {"first_seen", type date},
        {"leads_all_time", Int64.Type}, {"page_size_band", type text}})
in
    Source


// dim_seller   (drill-through target)
let
    Source = fnLoadCsv("dim_seller.csv", {
        {"seller_id", type text}, {"mql_id", type text}, {"won_date", type date}, {"sr", type text},
        {"sdr", type text}, {"business_segment", type text}, {"lead_type", type text},
        {"value_tier", type text}, {"has_full_window", type logical}, {"observed_days", Int64.Type},
        {"first_sale", type date}, {"days_to_first_sale", Int64.Type}, {"gmv_90d", Currency.Type},
        {"orders_90d", Int64.Type}, {"gmv_total", Currency.Type}, {"orders_total", Int64.Type}})
in
    Source


// dim_sales_rep   (row-level security lives here)
let
    Source = fnLoadCsv("dim_sales_rep.csv", {{"sr", type text}, {"rep_email", type text}})
in
    Source


// fact_lead_forecast   (daily actuals, fitted values and 8-week forecast)
let
    Source = fnLoadCsv("fact_lead_forecast.csv", {
        {"date", type date}, {"actual", type number}, {"fitted", type number},
        {"forecast", type number}, {"forecast_low", type number}, {"forecast_high", type number}})
in
    Source


// fact_pipeline_projection   (forecast leads -> wins -> 90-day GMV)
let
    Source = fnLoadCsv("fact_pipeline_projection.csv", {
        {"week_start", type date}, {"origin_name", type text}, {"scenario", type text},
        {"expected_leads", type number}, {"expected_wins", type number},
        {"expected_active_sellers", type number}, {"expected_gmv_90d", Currency.Type}}),
    ScenarioSort = Table.AddColumn(Source, "scenario_sort", each
                       if [scenario] = "Low" then 1 else if [scenario] = "Base" then 2 else 3, Int64.Type)
in
    ScenarioSort


// Supporting tables (disconnected, used as-is on the Model and DQ pages)
// data_quality_log
let Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"table", type text}, {"check", type text},
        {"rows_affected", Int64.Type}, {"action", type text}, {"impact", type text}}) in Source

// forecast_backtest_scores
let Source = fnLoadCsv("forecast_backtest_scores.csv", {
        {"model", type text}, {"wape_daily", type number}, {"mape_weekly", type number},
        {"bias_pct", type number}, {"holdout_start", type date}, {"holdout_end", type date}}) in Source

// lead_tier_validation
let Source = fnLoadCsv("lead_tier_validation.csv", {
        {"tier", type text}, {"leads", Int64.Type}, {"won", Int64.Type}, {"conversion", type number},
        {"lift_vs_average", type number}, {"share_of_wins", type number}, {"test_auc", type number}}) in Source

// lead_score_coefficients
let Source = fnLoadCsv("lead_score_coefficients.csv", {
        {"feature", type text}, {"coefficient", type number}}) in Source

// projection_assumptions
let Source = fnLoadCsv("projection_assumptions.csv", {
        {"assumption", type text}, {"value", type text}}) in Source
