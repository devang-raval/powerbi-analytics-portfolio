// Telco Churn & Revenue at Risk - Power Query (M)

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\Telco Churn\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// dim_customer  (one row per customer: attributes, features, model score, labels, 12-month projection)
let
    Source = fnLoadCsv("dim_customer.csv", {
        {"customer_key", Int64.Type}, {"customerID", type text}, {"gender", type text}, {"SeniorCitizen", type text},
        {"Partner", type text}, {"Dependents", type text}, {"tenure", Int64.Type}, {"tenure_band", type text},
        {"Contract", type text}, {"PaperlessBilling", type text}, {"PaymentMethod", type text},
        {"InternetService", type text}, {"MonthlyCharges", Currency.Type}, {"TotalCharges", Currency.Type},
        {"churned", Int64.Type}, {"n_addons", Int64.Type}, {"n_streaming", Int64.Type}, {"n_services", Int64.Type},
        {"auto_pay", Int64.Type}, {"e_check", Int64.Type}, {"has_family", Int64.Type},
        {"price_change_pct", type number}, {"charge_band", type text}, {"charge_per_service", Currency.Type},
        {"churn_score", type number}, {"risk_tier", type text}, {"exp_revenue_12m", Currency.Type},
        {"p_active_in_12m", type number}, {"value_tier", type text}, {"action", type text},
        {"score_if_one_year", type number}, {"scenario_score_drop", type number}, {"team", type text},
        {"tenure_band_sort", Int64.Type}, {"charge_band_sort", Int64.Type}, {"risk_tier_sort", Int64.Type},
        {"action_sort", Int64.Type}}),
    Status = Table.AddColumn(Source, "status", each if [churned] = 1 then "Churned" else "Active", type text)
in
    Status


// fact_customer_service  (customer x service, long format - 9 rows per customer)
let
    Source = fnLoadCsv("fact_customer_service.csv", {
        {"customer_key", Int64.Type}, {"service", type text}, {"status", type text}, {"has_service", Int64.Type}})
in
    Source


// dim_service, dim_team (RLS)
let
    Source = fnLoadCsv("dim_service.csv", {{"service", type text}, {"service_group", type text}, {"service_sort", Int64.Type}})
in
    Source

let
    Source = fnLoadCsv("dim_team.csv", {{"team", type text}, {"team_email", type text}})
in
    Source


// Forecast and survival tables (pre-computed in Python, disconnected)
// fact_survival_curve
let
    Source = fnLoadCsv("fact_survival_curve.csv", {
        {"contract", type text}, {"tenure_month", Int64.Type}, {"hazard", type number},
        {"survival", type number}, {"at_risk", Int64.Type}})
in
    Source

// fact_mrr_forecast
let
    Source = fnLoadCsv("fact_mrr_forecast.csv", {
        {"month", Int64.Type}, {"expected_mrr", Currency.Type}, {"mrr_low", Currency.Type},
        {"mrr_high", Currency.Type}, {"mrr_retained_pct", type number}})
in
    Source

// fact_mrr_forecast_by_contract
let
    Source = fnLoadCsv("fact_mrr_forecast_by_contract.csv", {
        {"month", Int64.Type}, {"contract", type text}, {"expected_mrr", Currency.Type}})
in
    Source

// survival_validation
let
    Source = fnLoadCsv("survival_validation.csv", {
        {"contract", type text}, {"test_customers", Int64.Type}, {"actual_churners", Int64.Type},
        {"expected_churners", type number}, {"error_pct", type number}})
in
    Source


// Model outputs (disconnected)
// churn_odds_ratios
let
    Source = fnLoadCsv("churn_odds_ratios.csv", {
        {"feature", type text}, {"odds_ratio", type number}, {"ci_low", type number},
        {"ci_high", type number}, {"p_value", type number}}),
    Sig = Table.AddColumn(Source, "significant", each [p_value] < 0.05, type logical)
in
    Sig

// churn_model_scores
let
    Source = fnLoadCsv("churn_model_scores.csv", {
        {"model", type text}, {"auc", type number}, {"avg_precision", type number}, {"brier", type number},
        {"top_decile_churn_rate", type number}, {"top_decile_lift", type number},
        {"test_customers", Int64.Type}, {"selected", type logical}})
in
    Source

// churn_gains_curve
let
    Source = fnLoadCsv("churn_gains_curve.csv", {
        {"model", type text}, {"share_contacted", type number}, {"share_of_churners_caught", type number}})
in
    Source

// risk_tier_validation
let
    Source = fnLoadCsv("risk_tier_validation.csv", {
        {"risk_tier", type text}, {"customers", Int64.Type}, {"churned", Int64.Type}, {"churn_rate", type number},
        {"avg_score", type number}, {"share_of_churners", type number}})
in
    Source

// retention_scenario
let
    Source = fnLoadCsv("retention_scenario.csv", {
        {"customers_targeted", Int64.Type}, {"mrr_targeted", Currency.Type}, {"avg_score_now", type number},
        {"avg_score_one_year", type number}, {"expected_churners_now", type number},
        {"expected_churners_one_year", type number}, {"churners_avoided_if_all_accept", type number},
        {"mrr_protected_if_all_accept", Currency.Type}})
in
    Source

// data_quality_log
let
    Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"check", type text}, {"rows_affected", Int64.Type},
        {"action", type text}, {"impact", type text}})
in
    Source
