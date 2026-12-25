// India Air Quality (Ahmedabad focus) - Power Query (M)

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\India Air Quality\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// fact_air_daily  (one row per city-day, 26 cities, Jan 2015 - Jul 2020)
let
    Pollutants = {"PM2.5", "PM10", "NO", "NO2", "NOx", "NH3", "CO", "SO2", "O3", "Benzene", "Toluene", "Xylene",
                  "CO_8h_max", "O3_8h_max"},
    SubIdx     = {"si_PM10", "si_PM2.5", "si_NO2", "si_SO2", "si_NH3", "si_CO", "si_O3"},
    Types      = {{"City", type text}, {"Date", type date}, {"hours_recorded", Int64.Type},
                  {"aqi", type number}, {"aqi_bucket", type text}, {"dominant_pollutant", type text},
                  {"sub_indices_available", Int64.Type}, {"aqi_published", type number},
                  {"bucket_published", type text}, {"aqi_if_co_kept", type number}, {"year", Int64.Type},
                  {"month", Int64.Type}, {"season", type text}, {"dow", type text}, {"is_weekend", Int64.Type},
                  {"diwali_offset", type number}, {"lockdown_phase", type text}, {"month_completeness", type number},
                  {"month_status", type text}, {"episode_id", Int64.Type}, {"in_episode", Int64.Type},
                  {"bucket_sort", Int64.Type}, {"season_sort", Int64.Type}}
                 & List.Transform(Pollutants & SubIdx, each {_, type number}),
    Source     = fnLoadCsv("fact_air_daily.csv", Types)
in
    Source


// fact_hour_profile  (city x season x hour of day)
let
    Source = fnLoadCsv("fact_hour_profile.csv", {
        {"City", type text}, {"season", type text}, {"hour", Int64.Type}, {"PM2.5", type number},
        {"NO2", type number}, {"O3", type number}, {"CO", type number}})
in
    Source


// Dimensions
// dim_city
let
    Source = fnLoadCsv("dim_city.csv", {
        {"City", type text}, {"State", type text}, {"stations", Int64.Type}, {"region", type text},
        {"forecast_city", Int64.Type}, {"tier_2019", type text}, {"first_valid_day", type date},
        {"last_valid_day", type date}}),
    Geo = Table.AddColumn(Source, "City, State", each [City] & ", " & [State] & ", India", type text)
in
    Geo

// dim_region_team (RLS)
let
    Source = fnLoadCsv("dim_region_team.csv", {{"region", type text}, {"team_email", type text}})
in
    Source

// dim_aqi_bucket
let
    Source = fnLoadCsv("dim_aqi_bucket.csv", {
        {"aqi_bucket", type text}, {"aqi_low", Int64.Type}, {"aqi_high", Int64.Type}, {"color", type text},
        {"bucket_sort", Int64.Type}})
in
    Source

// aqi_breakpoints (reference)
let
    Source = fnLoadCsv("aqi_breakpoints.csv", {
        {"pollutant", type text}, {"band", Int64.Type}, {"conc_low", type number}, {"conc_high", type number},
        {"index_low", Int64.Type}, {"index_high", Int64.Type}, {"unit", type text}, {"averaging", type text}})
in
    Source


// Forecast and outlook
// fact_forecast  (city x target date x horizon 1/3/7)
let
    Source = fnLoadCsv("fact_forecast.csv", {
        {"City", type text}, {"origin", type date}, {"date", type date}, {"horizon_days", Int64.Type},
        {"period", type text}, {"actual", type number}, {"Persistence", type number},
        {"Climatology", type number}, {"Ridge (log)", type number}, {"Gradient boosting", type number},
        {"forecast", type number}, {"alert_forecast", Int64.Type}, {"alert_actual", type number}})
in
    Source

// forecast_scores
let
    Source = fnLoadCsv("forecast_scores.csv", {
        {"horizon_days", Int64.Type}, {"model", type text}, {"mae", type number}, {"bias", type number},
        {"alert_precision", type number}, {"alert_recall", type number}, {"alert_days_actual", Int64.Type},
        {"test_rows", Int64.Type}, {"mae_lockdown", type number}, {"skill_vs_persistence", type number},
        {"selected", type logical}})
in
    Source

// forecast_scores_by_city
let
    Source = fnLoadCsv("forecast_scores_by_city.csv", {
        {"City", type text}, {"horizon_days", Int64.Type}, {"test_days", Int64.Type}, {"mean_pm25", type number},
        {"mae_persistence", type number}, {"mae_model", type number}, {"alert_days", Int64.Type},
        {"alerts_caught", Int64.Type}, {"false_alerts", Int64.Type}, {"skill_vs_persistence", type number}})
in
    Source

// fact_outlook_2020h2
let
    Source = fnLoadCsv("fact_outlook_2020h2.csv", {
        {"City", type text}, {"month", Int64.Type}, {"normal_pm25", type number}, {"low", type number},
        {"high", type number}, {"share_days_over_90", type number}, {"month_start", type date}})
in
    Source


// Analysis tables
// lockdown_effects
let
    Source = fnLoadCsv("lockdown_effects.csv", {
        {"City", type text}, {"pollutant", type text}, {"lockdown_effect", type number}, {"raw_change", type number},
        {"lockdown_2020", type number}, {"lockdown_baseline", type number}})
in
    Source

// diwali_curve
let
    Source = fnLoadCsv("diwali_curve.csv", {
        {"days_from_diwali", Int64.Type}, {"median_ratio", type number}, {"q25", type number}, {"q75", type number}})
in
    Source

// pollution_episodes
let
    Source = fnLoadCsv("pollution_episodes.csv", {
        {"episode_id", Int64.Type}, {"City", type text}, {"start", type date}, {"end", type date},
        {"days", Int64.Type}, {"peak_aqi", type number}, {"mean_aqi", type number}, {"mean_pm25", type number},
        {"season", type text}, {"main_pollutant", type text}})
in
    Source

// city_year_scorecard
let
    Source = fnLoadCsv("city_year_scorecard.csv", {
        {"City", type text}, {"year", Int64.Type}, {"days", Int64.Type}, {"valid_days", Int64.Type},
        {"median_aqi", type number}, {"mean_pm25", type number}, {"poor_or_worse_days", Int64.Type},
        {"episode_days", Int64.Type}, {"main_pollutant", type text}, {"coverage", type number},
        {"share_poor_or_worse", type number}, {"tier", type text}})
in
    Source

// data_quality_log
let
    Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"check", type text}, {"rows_affected", Int64.Type},
        {"action", type text}, {"impact", type text}})
in
    Source
