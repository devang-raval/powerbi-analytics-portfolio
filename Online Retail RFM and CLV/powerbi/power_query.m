// Online Retail RFM & CLV - Power Query (M)

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\Online Retail RFM and CLV\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


// Function: fnLoadCsv
(fileName as text, columnTypes as list) as table =>
let
    Source   = Csv.Document(File.Contents(DataFolder & fileName),
                   [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks   = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed    = Table.TransformColumnTypes(Blanks, columnTypes, "en-US")
in
    Typed


// fact_invoice  (header: one row per invoice, incl. cancellations)
let
    Source = fnLoadCsv("fact_invoice.csv", {
        {"invoice_key", Int64.Type}, {"invoice_no", type text}, {"invoice_date", type date},
        {"invoice_hour", Int64.Type}, {"customer_key", Int64.Type}, {"country", type text},
        {"is_cancellation", Int64.Type}, {"lines", Int64.Type}, {"units", Int64.Type},
        {"merchandise_value", Currency.Type}, {"fees_value", Currency.Type}})
in
    Source


// fact_invoice_line  (1.03M rows - keys and numbers only, text lives in dimensions)
let
    Source = fnLoadCsv("fact_invoice_line.csv", {
        {"invoice_key", Int64.Type}, {"product_key", Int64.Type}, {"line_type", type text},
        {"quantity", Int64.Type}, {"unit_price", Currency.Type}, {"line_value", Currency.Type}})
in
    Source


// dim_customer  (key 0 = Guest; labels from RFM, BG/NBD and Gamma-Gamma)
let
    Source = fnLoadCsv("dim_customer.csv", {
        {"customer_key", Int64.Type}, {"first_purchase", type date}, {"last_purchase", type date},
        {"orders", Int64.Type}, {"gross_sales", Currency.Type}, {"avg_order_value", Currency.Type},
        {"avg_units_per_order", type number}, {"returns_value", Currency.Type}, {"net_sales", Currency.Type},
        {"return_rate", type number}, {"recency_days", Int64.Type}, {"tenure_days", Int64.Type},
        {"active_days", Int64.Type}, {"median_days_between_orders", type number}, {"distinct_products", Int64.Type},
        {"country", type text}, {"cohort_month", type text}, {"p_alive", type number},
        {"exp_purchases_26w", type number}, {"exp_order_value", Currency.Type}, {"clv_6m", Currency.Type},
        {"clv_12m", Currency.Type}, {"avg_gap_days", type number}, {"r_score", Int64.Type}, {"f_score", Int64.Type},
        {"m_score", Int64.Type}, {"rfm_code", type text}, {"rfm_segment", type text}, {"segment_order", Int64.Type},
        {"activity_status", type text}, {"clv_tier", type text}}),
    Label = Table.AddColumn(Source, "customer_label", each
        if [customer_key] = 0 then "Guest" else "Customer " & Text.From([customer_key]), type text),
    StatusSort = Table.AddColumn(Label, "activity_sort", each
        List.PositionOf({"Active", "Slipping", "Likely churned", "New (one order so far)", "Lapsed one-time buyer",
                         "No purchases in window", "Guest (no customer ID)"}, [activity_status]) + 1, Int64.Type),
    TierSort = Table.AddColumn(StatusSort, "clv_tier_sort", each
        List.PositionOf({"Top 10%", "Next 20%", "Remaining 70%"}, [clv_tier]) + 1, Int64.Type)
in
    TierSort


// dim_product
let
    Source = fnLoadCsv("dim_product.csv", {
        {"product_key", Int64.Type}, {"stock_code", type text}, {"description", type text},
        {"line_type_main", type text}, {"sales_value", Currency.Type}, {"units", Int64.Type}, {"orders", Int64.Type},
        {"customers", Int64.Type}, {"avg_price", Currency.Type}, {"first_sold", type datetime},
        {"last_sold", type datetime}, {"returns_value", Currency.Type}, {"return_rate", type number},
        {"abc_class", type text}, {"high_return_flag", type logical}, {"is_merchandise", Int64.Type}}),
    // Title-case for display; stock codes stay as text (leading zeros and letter suffixes matter)
    Proper = Table.TransformColumns(Source, {{"description", Text.Proper, type text}})
in
    Proper


// dim_country
let Source = fnLoadCsv("dim_country.csv", {
        {"country", type text}, {"market", type text}, {"sales_team", type text}}) in Source

// dim_sales_team  (row-level security)
let Source = fnLoadCsv("dim_sales_team.csv", {{"sales_team", type text}, {"team_email", type text}}) in Source


// Pre-aggregated / model output tables
// fact_cohort  (cohort x months since first purchase, full months only)
let Source = fnLoadCsv("fact_cohort.csv", {
        {"cohort_month", type date}, {"months_since_first", Int64.Type}, {"active_customers", Int64.Type},
        {"cohort_size", Int64.Type}, {"retention", type number}}) in Source

// fact_monthly_revenue  (actuals + 6-month forecast)
let Source = fnLoadCsv("fact_monthly_revenue.csv", {
        {"month", type date}, {"actual", Currency.Type}, {"forecast", Currency.Type},
        {"forecast_low", Currency.Type}, {"forecast_high", Currency.Type}, {"model", type text}}) in Source

// revenue_backtest_scores
let Source = fnLoadCsv("revenue_backtest_scores.csv", {
        {"model", type text}, {"mape", type number}, {"wape", type number}, {"bias_pct", type number},
        {"abs_pct_err_p80", type number}, {"selected", type logical}}) in Source

// clv_validation
let Source = fnLoadCsv("clv_validation.csv", {
        {"model", type text}, {"customers", Int64.Type}, {"actual_purchases_total", type number},
        {"pred_purchases_total", type number}, {"purchases_mae", type number}, {"actual_value_total", Currency.Type},
        {"pred_value_total", Currency.Type}, {"value_mae", type number}, {"spearman_value", type number},
        {"top_decile_capture", type number}}) in Source

// clv_validation_by_frequency
let Source = fnLoadCsv("clv_validation_by_frequency.csv", {
        {"freq", Int64.Type}, {"actual_purchases", type number}, {"pred_purchases", type number},
        {"naive_purchases", type number}}) in Source

// activity_status_validation
let Source = fnLoadCsv("activity_status_validation.csv", {
        {"method", type text}, {"status", type text}, {"customers", Int64.Type},
        {"bought_in_next_26_weeks", type number}}) in Source

// data_quality_log
let Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"check", type text}, {"rows_affected", Int64.Type}, {"action", type text},
        {"impact", type text}, {"revenue_affected_gbp", Currency.Type}}) in Source
