// Marketing Campaigns & A/B Test - Power Query (M)

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\Marketing Campaigns AB Test\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// BANK TELEMARKETING
// fact_bank_call  (one row per customer per campaign: 41,176 calls, May 2008 - Nov 2010)
let
    Source = fnLoadCsv("fact_bank_call.csv", {
        {"call_id", Int64.Type}, {"year_month", type text}, {"month_start", type date}, {"year", Int64.Type},
        {"month_num", Int64.Type}, {"quarter", type text}, {"period", type text}, {"age", Int64.Type},
        {"age_band", type text}, {"job", type text}, {"marital", type text}, {"education", type text},
        {"default", type text}, {"housing", type text}, {"loan", type text}, {"has_any_loan", Int64.Type},
        {"contact", type text}, {"day_of_week", type text}, {"calls_this_campaign", Int64.Type},
        {"calls_band", type text}, {"previous", Int64.Type}, {"contacted_before", Int64.Type},
        {"pdays", Int64.Type}, {"prev_outcome", type text}, {"duration", Int64.Type}, {"duration_min", type number},
        {"emp_var_rate", type number}, {"cons_price_idx", type number}, {"cons_conf_idx", type number},
        {"euribor3m", type number}, {"nr_employed", type number}, {"rate_band", type text},
        {"subscribed", Int64.Type}, {"lead_score", type number}, {"lead_tier", type text},
        {"oot_score", type number}, {"age_band_sort", Int64.Type}, {"lead_tier_sort", Int64.Type},
        {"calls_band_sort", Int64.Type}})
in
    Source

// dim_contact_team (RLS by channel)
let
    Source = fnLoadCsv("dim_contact_team.csv", {{"contact", type text}, {"team", type text}, {"team_email", type text}})
in
    Source

// call_cap_policy
let
    Source = fnLoadCsv("call_cap_policy.csv", {
        {"max_calls", Int64.Type}, {"calls_made", Int64.Type}, {"subscriptions_kept", Int64.Type},
        {"share_of_calls", type number}, {"share_of_subscriptions", type number}, {"calls_saved_share", type number},
        {"subscriptions_lost_share", type number}, {"kept_low", type number}, {"kept_high", type number},
        {"subs_per_100_calls", type number}, {"period", type text}})
in
    Source

// call_attempt_conversion
let
    Source = fnLoadCsv("call_attempt_conversion.csv", {
        {"attempt", Int64.Type}, {"customers_reached", Int64.Type}, {"subscribed_on_this_call", Int64.Type},
        {"conversion_on_this_call", type number}, {"period", type text}})
in
    Source

// lead_model_scores
let
    Source = fnLoadCsv("lead_model_scores.csv", {
        {"model", type text}, {"features", type text}, {"algorithm", type text}, {"auc", type number},
        {"avg_precision", type number}, {"brier", type number}, {"top_decile_rate", type number},
        {"mean_predicted", type number}, {"actual_rate", type number}, {"train_rows", Int64.Type},
        {"test_rows", Int64.Type}, {"top_decile_lift", type number}, {"selected", type logical},
        {"auc_random_cv_all_periods", type number}, {"recal_logit_shift", type number},
        {"recal_total_error_after", type number}, {"raw_total_error_after", type number},
        {"recal_monthly_mape_after", type number}})
in
    Source

// lead_gains_curve
let
    Source = fnLoadCsv("lead_gains_curve.csv", {
        {"model", type text}, {"share_called", type number}, {"share_of_subscribers", type number}})
in
    Source

// lead_tier_validation
let
    Source = fnLoadCsv("lead_tier_validation.csv", {
        {"lead_tier", type text}, {"calls", Int64.Type}, {"subscribed", Int64.Type}, {"rate", type number},
        {"avg_score", type number}, {"share_of_subscribers", type number}, {"share_of_calls", type number}})
in
    Source

// fact_bank_forecast_check
let
    Source = fnLoadCsv("fact_bank_forecast_check.csv", {
        {"year_month", type text}, {"calls", Int64.Type}, {"actual", Int64.Type}, {"expected_raw", type number},
        {"expected_recalibrated", type number}, {"used_for_recalibration", Int64.Type}, {"error_raw", type number},
        {"error_recalibrated", type number}}),
    MonthStart = Table.AddColumn(Source, "month_start", each Date.FromText([year_month] & "-01"), type date)
in
    MonthStart

// subscription_odds_ratios
let
    Source = fnLoadCsv("subscription_odds_ratios.csv", {
        {"feature", type text}, {"odds_ratio", type number}, {"ci_low", type number}, {"ci_high", type number},
        {"p_value", type number}})
in
    Source


// A/B TEST
// fact_ab_cube  (group x busiest day x hour x exposure band; users and conversions)
let
    Source = fnLoadCsv("fact_ab_cube.csv", {
        {"group", type text}, {"most_ads_day", type text}, {"most_ads_hour", Int64.Type}, {"daypart", type text},
        {"ads_band", type text}, {"ads_band_sort", Int64.Type}, {"users", Int64.Type}, {"conversions", Int64.Type}}),
    DaySort = Table.AddColumn(Source, "day_sort",
        each List.PositionOf({"Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"},
                             [most_ads_day]) + 1, Int64.Type)
in
    DaySort

// ab_summary (one row: the read-out)
let
    Source = Csv.Document(File.Contents(DataFolder & "ab_summary.csv"), [Delimiter = ",", Encoding = 65001]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted,
        List.Transform(Table.ColumnNames(Promoted), each {_, type number}), "en-US")
in
    Typed

// ab_lift_by_exposure / ab_lift_by_day / ab_lift_by_daypart  (same shape; repeat with the file and key column)
let
    Source = fnLoadCsv("ab_lift_by_exposure.csv", {
        {"p_ad", type number}, {"p_psa", type number}, {"abs_lift", type number}, {"rel_lift", type number},
        {"z", type number}, {"p_value", type number}, {"ci_low", type number}, {"ci_high", type number},
        {"ads_band", type text}, {"users_ad", Int64.Type}, {"users_psa", Int64.Type},
        {"share_of_incremental", type number}}),
    Sig = Table.AddColumn(Source, "significant", each [p_value] < 0.05, type logical)
in
    Sig

// data_quality_log
let
    Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"source", type text}, {"check", type text}, {"rows_affected", Int64.Type},
        {"action", type text}, {"impact", type text}})
in
    Source
