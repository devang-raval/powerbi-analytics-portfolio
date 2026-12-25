// Olist E-commerce Operations - Power Query (M)
// Each block = one query. New Source > Blank Query > Advanced Editor,
// paste, then rename the query to the name in its header.


// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\Olist Ecommerce Operations\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// fact_order  (one row per order)
let
    Source = fnLoadCsv("fact_order.csv", {
        {"order_key", Int64.Type}, {"customer_key", Int64.Type}, {"main_seller_key", Int64.Type},
        {"order_id", type text}, {"purchase_date", type date}, {"approved_at_date", type date},
        {"delivered_carrier_date", type date}, {"delivered_customer_date", type date},
        {"estimated_delivery_date", type date}, {"purchase_hour", Int64.Type}, {"purchase_weekday", type text},
        {"order_status", type text}, {"delivery_outcome", type text}, {"delivery_bucket", type text},
        {"in_analysis_window", type logical}, {"is_delivery_scored", type logical}, {"is_late", type logical},
        {"days_vs_promise", Int64.Type}, {"delivery_days", type number}, {"promised_days", type number},
        {"handling_days", type number}, {"transit_days", type number}, {"approval_hours", type number},
        {"missed_ship_limit", type logical}, {"customer_state", type text}, {"main_seller_state", type text},
        {"main_category", type text}, {"same_state", type logical}, {"distance_km", type number},
        {"n_items", Int64.Type}, {"n_sellers", Int64.Type}, {"items_value", Currency.Type},
        {"freight_value", Currency.Type}, {"freight_ratio", type number}, {"total_weight_g", type number},
        {"payment_type", type text}, {"payment_installments", Int64.Type}, {"review_score", Int64.Type},
        {"sentiment", type text}, {"has_comment", type logical}, {"review_before_delivery", type logical},
        {"mentions_strike", Int64.Type}, {"late_risk_score", type number}, {"late_risk_tier", type text},
        {"risk_sample", type text}, {"is_first_order", type logical}, {"customer_order_seq", Int64.Type},
        {"seller_prior_late_rate", type number},
        {"topic_not_received", Int64.Type}, {"topic_late_delivery", Int64.Type},
        {"topic_wrong_or_missing_item", Int64.Type}, {"topic_damaged_or_defective", Int64.Type},
        {"topic_poor_quality", Int64.Type}, {"topic_seller_or_support", Int64.Type},
        {"topic_praised_delivery", Int64.Type}}),
    // Bucket labels carry a "1. " prefix for ordering; keep a clean label and a sort key
    BucketSort  = Table.AddColumn(Source, "delivery_bucket_sort", each
                      if [delivery_bucket] = null then null else Number.FromText(Text.BeforeDelimiter([delivery_bucket], ".")),
                      Int64.Type),
    BucketLabel = Table.TransformColumns(BucketSort, {{"delivery_bucket", each
                      if _ = null then null else Text.AfterDelimiter(_, ". "), type text}}),
    TierSort    = Table.AddColumn(BucketLabel, "late_risk_tier_sort", each
                      if [late_risk_tier] = "High" then 1 else if [late_risk_tier] = "Medium" then 2
                      else if [late_risk_tier] = "Low" then 3 else 4, Int64.Type)
in
    TierSort


// fact_order_item
let
    Source = fnLoadCsv("fact_order_item.csv", {
        {"order_key", Int64.Type}, {"product_key", Int64.Type}, {"seller_key", Int64.Type},
        {"order_item_id", Int64.Type}, {"price", Currency.Type}, {"freight_value", Currency.Type},
        {"shipping_limit_date", type date}, {"category", type text}, {"purchase_date", type date}})
in
    Source


// fact_payment
let
    Source = fnLoadCsv("fact_payment.csv", {
        {"order_key", Int64.Type}, {"payment_sequential", Int64.Type}, {"payment_type", type text},
        {"payment_installments", Int64.Type}, {"payment_value", Currency.Type}})
in
    Source


// fact_review  (text kept for the "read the reviews" table, capped at 500 chars)
let
    Source = fnLoadCsv("fact_review.csv", {
        {"order_key", Int64.Type}, {"review_id", type text}, {"review_score", Int64.Type},
        {"review_creation_date", type date}, {"comment", type text}, {"has_comment", type logical}})
in
    Source


// Dimensions
// dim_customer
let Source = fnLoadCsv("dim_customer.csv", {
        {"customer_key", Int64.Type}, {"customer_city", type text}, {"customer_state", type text},
        {"customer_region", type text}, {"lat", type number}, {"lng", type number},
        {"first_order_date", type date}, {"orders", Int64.Type}}) in Source

// dim_seller
let Source = fnLoadCsv("dim_seller.csv", {
        {"seller_key", Int64.Type}, {"seller_city", type text}, {"seller_state", type text},
        {"seller_region", type text}, {"lat", type number}, {"lng", type number}, {"orders", Int64.Type},
        {"late_rate", type number}, {"avg_review", type number}, {"seller_size_band", type text}}) in Source

// dim_product
let Source = fnLoadCsv("dim_product.csv", {
        {"product_key", Int64.Type}, {"category", type text}, {"product_weight_g", type number},
        {"volume_cm3", type number}, {"product_photos_qty", Int64.Type}}) in Source

// dim_category
let Source = fnLoadCsv("dim_category.csv", {
        {"category", type text}, {"orders_all_time", Int64.Type}, {"category_rank", Int64.Type}}) in Source

// dim_state  (map_label = "Bahia, Brazil" so the map visual never puts BA in another country)
let Source = fnLoadCsv("dim_state.csv", {
        {"state", type text}, {"state_name", type text}, {"region", type text}, {"map_label", type text},
        {"lat", type number}, {"lng", type number}}) in Source

// dim_region_manager  (row-level security)
let Source = fnLoadCsv("dim_region_manager.csv", {{"region", type text}, {"manager_email", type text}}) in Source


// Model outputs and supporting tables
// fact_order_forecast
let Source = fnLoadCsv("fact_order_forecast.csv", {
        {"week_start", type date}, {"series", type text}, {"actual", type number}, {"is_capped_spike", type logical},
        {"forecast", type number}, {"forecast_low", type number}, {"forecast_high", type number},
        {"model", type text}}) in Source

// forecast_backtest_scores
let Source = fnLoadCsv("forecast_backtest_scores.csv", {
        {"series", type text}, {"model", type text}, {"wape", type number}, {"bias_pct", type number},
        {"abs_pct_err_p80", type number}, {"selected", type logical}}) in Source

// late_risk_validation
let Source = fnLoadCsv("late_risk_validation.csv", {
        {"tier", type text}, {"orders", Int64.Type}, {"late", Int64.Type}, {"late_rate", type number},
        {"share_of_late_orders", type number}, {"lift_vs_average", type number}, {"test_auc", type number},
        {"test_avg_precision", type number}, {"test_base_rate", type number}}) in Source

// late_risk_feature_importance
let Source = fnLoadCsv("late_risk_feature_importance.csv", {{"feature", type text}, {"auc_drop", type number}}) in Source

// topic_validation
let Source = fnLoadCsv("topic_validation.csv", {
        {"topic", type text}, {"reviews_tagged", Int64.Type}, {"share_of_negative_reviews", type number},
        {"avg_score_when_tagged", type number}, {"late_rate_when_tagged", type number},
        {"late_rate_all_commented", type number}}) in Source

// promise_whatif  (disconnected - drives the "tighten the promise" slider)
let Source = fnLoadCsv("promise_whatif.csv", {
        {"days_removed_from_promise", Int64.Type}, {"late_rate", type number},
        {"avg_promised_days", type number}}) in Source

// data_quality_log
let Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"table", type text}, {"check", type text}, {"rows_affected", Int64.Type},
        {"action", type text}, {"impact", type text}}) in Source
