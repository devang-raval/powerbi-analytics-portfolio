// LifeSnaps Health Band - Power Query (M)
// The pipeline already separated real wear from Fitbit's filler days, built personal baselines and replaced the
// participant hashes with P01-P71 (see data_quality_log). These queries load the clean CSVs.

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\LifeSnaps Health Band\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// Facts
// fact_day  (6,908 participant-days from each participant's first valid day; activity and heart-rate
//            columns are blank on days the band wasn't worn 10+ hours, on purpose)
let
    Source = fnLoadCsv("fact_day.csv", {
        {"participant", type text}, {"date", type date}, {"study_day", Int64.Type}, {"study_week", Int64.Type},
        {"in_window", Int64.Type}, {"weekday", type text}, {"weekend", Int64.Type}, {"valid_day", Int64.Type},
        {"hours_worn", type number}, {"steps", type number}, {"calories", type number}, {"distance_m", type number},
        {"sedentary_minutes", type number}, {"light_minutes", type number}, {"moderate_minutes", type number},
        {"vigorous_minutes", type number}, {"resting_hr", type number}, {"rhr_baseline", type number},
        {"rhr_dev", type number}, {"rhr_z", type number}, {"steps_baseline", type number},
        {"sleep_hours", type number}, {"sleep_baseline", type number}, {"short_sleep", type number},
        {"sleep_efficiency", type number}, {"stress_score", type number}, {"spo2", type number},
        {"rmssd", type number}, {"nightly_temperature", type number}, {"ema_answered", Int64.Type},
        {"felt_tired", type number}, {"felt_tense", type number}, {"felt_rested", type number},
        {"felt_happy", type number}, {"felt_sad", type number}, {"felt_alert", type number},
        {"felt_neutral", type number}, {"day_status", type text}, {"activity_band", type text},
        {"valid_last7", type number}, {"days_since_valid", type number}, {"fading_risk", type number},
        {"fading_tier", type text}, {"fading_score_source", type text}, {"fading_next7", type number},
        {"day_status_sort", Int64.Type}, {"activity_band_sort", Int64.Type}, {"fading_tier_sort", Int64.Type}})
in
    Source

// fact_hour  (hourly wear and steps; worn = heart-rate signal in that hour)
let
    Source = fnLoadCsv("fact_hour.csv", {
        {"participant", type text}, {"date", type date}, {"hour", Int64.Type}, {"weekend", Int64.Type},
        {"valid_day", Int64.Type}, {"worn", Int64.Type}, {"steps", type number}, {"bpm", type number},
        {"calories", type number}})
in
    Source

// fact_survey  (survey scores in long format: survey + measure + score)
let
    Source = fnLoadCsv("fact_survey.csv", {
        {"participant", type text}, {"submitdate", type date}, {"survey", type text}, {"measure", type text},
        {"score", type number}})
in
    Source

// fact_engagement_forecast  (planning curve for a new 8-week study, by study day)
let
    Source = fnLoadCsv("fact_engagement_forecast.csv", {
        {"study_day", Int64.Type}, {"study_week", Int64.Type}, {"weekend", Int64.Type},
        {"expected_share_wearing", type number}, {"low", type number}, {"high", type number},
        {"expected_participants_wearing", type number}})
in
    Source


// Dimension
// dim_participant  (engagement, binned demographics, survey traits, RLS columns)
let
    Source = fnLoadCsv("dim_participant.csv", {
        {"participant", type text}, {"round", type text}, {"first_valid_day", type date},
        {"late_start_days", Int64.Type}, {"age", type text}, {"gender", type text}, {"bmi_band", type text},
        {"valid_days", Int64.Type}, {"adherence", type number}, {"last_valid_day", Int64.Type},
        {"dropped_out", Int64.Type}, {"week1_valid_days", Int64.Type}, {"week8_valid_days", Int64.Type},
        {"median_hours_worn", type number}, {"ema_days", Int64.Type}, {"median_steps", type number},
        {"median_rhr", type number}, {"median_sleep", type number}, {"engagement_tier", type text},
        {"engagement_tier_sort", Int64.Type}, {"participant_upn", type text}, {"coordinator_upn", type text},
        {"extraversion", type number}, {"agreeableness", type number}, {"conscientiousness", type number},
        {"stability", type number}, {"intellect", type number}, {"stai_first", type number},
        {"exercise_stage_latest", type text}})
in
    Source


// Analysis tables (disconnected)
// engagement_forecast_scores
let
    Source = fnLoadCsv("engagement_forecast_scores.csv", {
        {"model", type text}, {"mae_daily_share", type number}, {"bias_daily_share", type number},
        {"predicted_valid_days_per_person", type number}, {"actual_valid_days_per_person", type number},
        {"error_valid_days_pct", type number}, {"selected", type logical}})
in
    Source

// engagement_backtest_curves
let
    Source = fnLoadCsv("engagement_backtest_curves.csv", {
        {"model", type text}, {"study_day", Int64.Type}, {"predicted", type number}, {"actual_round2", type number}})
in
    Source

// engagement_forecast_summary
let
    Source = fnLoadCsv("engagement_forecast_summary.csv", {
        {"model", type text}, {"cohort", Int64.Type}, {"days", Int64.Type},
        {"expected_valid_participant_days", type number}, {"low", type number}, {"high", type number},
        {"max_possible", Int64.Type}, {"week1_share", type number}, {"week8_share", type number},
        {"week8_low", type number}, {"week8_high", type number}})
in
    Source

// rhr_forecast_scores
let
    Source = fnLoadCsv("rhr_forecast_scores.csv", {
        {"model", type text}, {"mae_bpm", type number}, {"within_3_bpm", type number}, {"bias_bpm", type number},
        {"days", Int64.Type}, {"participants", Int64.Type}})
in
    Source

// day_status_validation
let
    Source = fnLoadCsv("day_status_validation.csv", {
        {"day_status", type text}, {"days", Int64.Type}, {"stress_score", type number}, {"stress_days", Int64.Type},
        {"tired_share", type number}, {"tense_share", type number}, {"rested_share", type number},
        {"mood_days", Int64.Type}, {"steps", type number}})
in
    Source

// fading_model_scores
let
    Source = fnLoadCsv("fading_model_scores.csv", {
        {"model", type text}, {"auc", type number}, {"auc_low", type number}, {"auc_high", type number},
        {"avg_precision", type number}, {"top_decile_fade_rate", type number},
        {"top_decile_share_of_fades", type number}, {"rows", Int64.Type}, {"fades", Int64.Type},
        {"participants", Int64.Type}, {"base_rate", type number}, {"selected", type logical}})
in
    Source

// fading_model_coefficients
let
    Source = fnLoadCsv("fading_model_coefficients.csv", {{"feature", type text}, {"coef_per_sd", type number}})
in
    Source

// data_quality_log
let
    Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"check", type text}, {"rows_affected", Int64.Type}, {"action", type text},
        {"impact", type text}})
in
    Source
