// Rossmann Store Sales - Power Query (M)

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\Rossmann Store Sales\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// fact_daily_sales  (1.0M rows: one per store per day)
// Flags arrive as 0/1 integers - cheaper to store and to SUM than text booleans.
let
    Source = fnLoadCsv("fact_daily_sales.csv", {
        {"store_id", Int64.Type}, {"date", type date}, {"sales", Int64.Type}, {"customers", Int64.Type},
        {"is_open", Int64.Type}, {"is_promo", Int64.Type}, {"promo2_active", Int64.Type},
        {"holiday_code", type text}, {"is_school_holiday", Int64.Type}, {"is_valid_open_day", Int64.Type}})
in
    Source


// fact_forecast  (856 stores x 48 days, with 80% band)
let
    Source = fnLoadCsv("fact_forecast.csv", {
        {"store_id", Int64.Type}, {"date", type date}, {"is_open", Int64.Type}, {"is_promo", Int64.Type},
        {"holiday_code", type text}, {"is_school_holiday", Int64.Type}, {"forecast", Int64.Type},
        {"forecast_low", Int64.Type}, {"forecast_high", Int64.Type}})
in
    Source


// fact_backtest  (holdout 20 Jun - 31 Jul 2015: actual vs model vs baseline)
let
    Source = fnLoadCsv("fact_backtest.csv", {
        {"store_id", Int64.Type}, {"date", type date}, {"is_promo", Int64.Type}, {"actual", Int64.Type},
        {"forecast", type number}, {"baseline", type number}})
in
    Source


// dim_store  (attributes + all store-level labels)
let
    Source = fnLoadCsv("dim_store.csv", {
        {"store_id", Int64.Type}, {"store_type", type text}, {"assortment", type text},
        {"competitor_distance_m", type number}, {"competitor_open_date", type date},
        {"comp_open_date_assumed", type logical}, {"has_competitor_data", type logical},
        {"in_promo2", Int64.Type}, {"promo2_start", type date}, {"promo2_months", type text},
        {"is_gap_store", type logical}, {"in_forecast", type logical}, {"distance_band", type text},
        {"promo_sales_lift", type number}, {"promo_customer_lift", type number}, {"promo_basket_lift", type number},
        {"promo_responder", type text}, {"sales_per_day_h1_2014", type number}, {"sales_per_day_h1_2015", type number},
        {"yoy_growth_h1", type number}, {"growth_tier", type text}, {"competitor_opened", type date},
        {"sales_change_vs_chain", type number}, {"competitor_impact", type text},
        {"store_wape_holdout", type number}, {"forecast_reliability", type text}, {"manager_email", type text}}),
    // Readable label for slicers and tables
    Label = Table.AddColumn(Source, "store_label", each "Store " & Text.PadStart(Text.From([store_id]), 4, "0"), type text),
    DistanceSort = Table.AddColumn(Label, "distance_band_sort", each
        if [distance_band] = "Under 500 m" then 1 else if [distance_band] = "500 m - 2 km" then 2
        else if [distance_band] = "2-10 km" then 3 else if [distance_band] = "Over 10 km" then 4 else 5, Int64.Type),
    ResponderSort = Table.AddColumn(DistanceSort, "promo_responder_sort", each
        if [promo_responder] = "High" then 1 else if [promo_responder] = "Medium" then 2 else 3, Int64.Type)
in
    ResponderSort


// dim_holiday
let Source = fnLoadCsv("dim_holiday.csv", {{"holiday_code", type text}, {"holiday", type text}}) in Source

// forecast_backtest_scores
let Source = fnLoadCsv("forecast_backtest_scores.csv", {
        {"model", type text}, {"scope", type text}, {"rmspe", type number}, {"wape", type number},
        {"bias_pct", type number}}) in Source

// forecast_feature_importance
let Source = fnLoadCsv("forecast_feature_importance.csv", {{"feature", type text}, {"rmse_increase", type number}}) in Source

// competitor_placebo  (disconnected; histogram on the Competition page)
let Source = fnLoadCsv("competitor_placebo.csv", {{"placebo_sales_change", type number}}) in Source

// data_quality_log
let Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"table", type text}, {"check", type text}, {"rows_affected", Int64.Type},
        {"action", type text}, {"impact", type text}}) in Source
