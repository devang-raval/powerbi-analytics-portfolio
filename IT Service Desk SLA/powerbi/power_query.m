// IT Service Desk SLA - Power Query (M)

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\IT Service Desk SLA\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// fact_incident  (one row per ticket: open-time attributes, outcomes, breach score, labels)
// Dates in the CSV are ISO (yyyy-mm-dd), so en-US typing is safe on any locale.
let
    Source = fnLoadCsv("fact_incident.csv", {
        {"incident_key", Int64.Type}, {"number", type text}, {"opened_at", type datetime}, {"opened_date", type date},
        {"opened_hour", Int64.Type}, {"opened_dow", type text}, {"day_type", type text}, {"period", type text},
        {"in_window", Int64.Type}, {"priority", type text}, {"impact", type text}, {"urgency", type text},
        {"contact_type", type text}, {"category", type text}, {"subcategory", type text}, {"u_symptom", type text},
        {"location", type text}, {"caller_id", type text}, {"first_group", type text}, {"final_group", type text},
        {"made_sla", Int64.Type}, {"breached", Int64.Type}, {"resolved_at", type datetime},
        {"resolved_date", type date}, {"closed_at", type datetime}, {"resolution_hours", type number},
        {"closed_code", type text}, {"reassignment_count", Int64.Type}, {"reopen_count", Int64.Type},
        {"updates", Int64.Type}, {"groups_touched", Int64.Type}, {"changed_group", Int64.Type},
        {"ever_awaiting_user", Int64.Type}, {"problem_linked", Int64.Type}, {"ping_pong", Int64.Type},
        {"frequent_caller", Int64.Type}, {"caller_tickets_window", Int64.Type}, {"backlog_at_open", Int64.Type},
        {"breach_score", type number}, {"risk_tier", type text}, {"score_source", type text},
        {"priority_sort", Int64.Type}, {"risk_tier_sort", Int64.Type}}),
    Reassign = Table.AddColumn(Source, "reassign_band",
        each if [reassignment_count] >= 5 then "5+" else Text.From([reassignment_count]), type text)
in
    Reassign


// fact_incident_event  (141,712 updates - the raw lifecycle)
let
    Source = fnLoadCsv("fact_incident_event.csv", {
        {"incident_key", Int64.Type}, {"event_seq", Int64.Type}, {"incident_state", type text},
        {"sys_updated_at", type datetime}, {"assignment_group", type text}, {"assigned_to", type text},
        {"made_sla", Int64.Type}, {"reassignment_count", Int64.Type}})
in
    Source


// dim_group, dim_team (RLS)
let
    Source = fnLoadCsv("dim_group.csv", {
        {"group", type text}, {"tickets", Int64.Type}, {"sla_rate", type number}, {"ci_low", type number},
        {"ci_high", type number}, {"median_res_hours", type number}, {"ping_pong_rate", type number},
        {"scorecard", type text}, {"team", type text}, {"scorecard_sort", Int64.Type}})
in
    Source

let
    Source = fnLoadCsv("dim_team.csv", {{"team", type text}, {"team_email", type text}})
in
    Source


// fact_daily  (opened / resolved / backlog / SLA per day)
let
    Source = fnLoadCsv("fact_daily.csv", {
        {"date", type date}, {"opened", Int64.Type}, {"opened_1", Int64.Type}, {"opened_2", Int64.Type},
        {"opened_3", Int64.Type}, {"opened_4", Int64.Type}, {"resolved", Int64.Type},
        {"backlog_end_of_day", Int64.Type}, {"sla_met_rate", type number}, {"day_type", type text},
        {"dow", type text}, {"period", type text}})
in
    Source


// Forecast tables
// fact_volume_forecast
let
    Source = fnLoadCsv("fact_volume_forecast.csv", {
        {"date", type date}, {"forecast", type number}, {"low", type number}, {"high", type number},
        {"day_type", type text}, {"expected_breaches", type number}})
in
    Source

// fact_volume_forecast_by_priority
let
    Source = fnLoadCsv("fact_volume_forecast_by_priority.csv", {
        {"date", type date}, {"priority", type text}, {"expected_tickets", type number},
        {"expected_breaches", type number}})
in
    Source

// forecast_backtest
let
    Source = fnLoadCsv("forecast_backtest.csv", {
        {"date", type date}, {"actual", Int64.Type}, {"day_type", type text}, {"model", type text},
        {"forecast", type number}})
in
    Source

// forecast_backtest_scores
let
    Source = fnLoadCsv("forecast_backtest_scores.csv", {
        {"model", type text}, {"wape", type number}, {"mae", type number}, {"mae_working_days", type number},
        {"mae_holiday_bridge", type number}, {"bias_pct", type number}, {"selected", type logical},
        {"holdout_80pct_coverage", type number}})
in
    Source


// Model outputs (disconnected)
// breach_model_scores
let
    Source = fnLoadCsv("breach_model_scores.csv", {
        {"model", type text}, {"auc", type number}, {"avg_precision", type number}, {"brier", type number},
        {"top_decile_breach_rate", type number}, {"mean_predicted", type number}, {"actual_rate", type number},
        {"top_decile_lift", type number}, {"train_tickets", Int64.Type}, {"test_tickets", Int64.Type},
        {"selected", type logical}})
in
    Source

// breach_gains_curve
let
    Source = fnLoadCsv("breach_gains_curve.csv", {
        {"model", type text}, {"share_reviewed", type number}, {"share_of_breaches_caught", type number}})
in
    Source

// breach_feature_importance
let
    Source = fnLoadCsv("breach_feature_importance.csv", {
        {"feature", type text}, {"auc_drop", type number}, {"auc_drop_sd", type number}})
in
    Source

// risk_tier_validation
let
    Source = fnLoadCsv("risk_tier_validation.csv", {
        {"risk_tier", type text}, {"tickets", Int64.Type}, {"breached", Int64.Type}, {"breach_rate", type number},
        {"avg_score", type number}, {"share_of_breaches", type number}})
in
    Source

// data_quality_log
let
    Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"check", type text}, {"rows_affected", Int64.Type},
        {"action", type text}, {"impact", type text}})
in
    Source
