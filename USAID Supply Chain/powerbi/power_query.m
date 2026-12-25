// USAID Supply Chain Shipments - Power Query (M)
// The pipeline already resolved the 'See DN-304 (ID#:10589)' freight references, the two date formats and the
// text placeholders (see data_quality_log). These queries load the clean CSVs; the last block shows how to read
// the raw file itself, which needs special handling.

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\USAID Supply Chain\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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


// Facts (header / detail)
// fact_shipment  (7,030 shipments = ASN/DN numbers; freight and weight live here)
let
    Source = fnLoadCsv("fact_shipment.csv", {
        {"shipment_id", type text}, {"country", type text}, {"vendor", type text}, {"fulfill_via", type text},
        {"inco_term", type text}, {"mode", type text}, {"managed_by", type text}, {"project_code", type text},
        {"main_product_group", type text}, {"main_sub_class", type text}, {"lines", Int64.Type},
        {"items", Int64.Type}, {"packs", Int64.Type}, {"shipment_value", Currency.Type}, {"freight", Currency.Type},
        {"freight_status", type text}, {"weight_kg", type number}, {"weight_plausible", type text},
        {"insurance", Currency.Type}, {"freight_pct_value", type number}, {"freight_per_kg", type number},
        {"freight_tier", type text}, {"scheduled", type date}, {"delivered", type date}, {"quote_sent", type date},
        {"po_sent", type date}, {"delay_days", Int64.Type}, {"delay_band", type text}, {"late", Int64.Type},
        {"late_material", Int64.Type}, {"on_exact_day", Int64.Type}, {"schedule_suspect", Int64.Type},
        {"po_to_schedule_days", Int64.Type}, {"po_to_delivery_days", Int64.Type},
        {"quote_to_schedule_days", Int64.Type}, {"late_risk_score", type number}, {"risk_tier", type text},
        {"score_source", type text}, {"delay_band_sort", Int64.Type}, {"risk_tier_sort", Int64.Type},
        {"freight_tier_sort", Int64.Type}})
in
    Source

// fact_line  (10,324 line items; freight_alloc = shipment freight x the line's share of shipment value)
let
    Source = fnLoadCsv("fact_line.csv", {
        {"line_id", Int64.Type}, {"shipment_id", type text}, {"product_key", Int64.Type}, {"order_id", type text},
        {"quote_id", type text}, {"project_code", type text}, {"scheduled", type date}, {"delivered", type date},
        {"delay_days", Int64.Type}, {"late", Int64.Type}, {"late_material", Int64.Type}, {"packs", Int64.Type},
        {"line_value", Currency.Type}, {"pack_price", Currency.Type}, {"unit_price", type number},
        {"insurance", Currency.Type}, {"freight_alloc", Currency.Type}, {"weight_alloc_kg", type number},
        {"value_share_in_shipment", type number}, {"first_line", type text}, {"manufacturing_site", type text},
        {"quote_sent_status", type text}, {"po_sent_status", type text}, {"freight_raw_status", type text},
        {"zero_value", Int64.Type}})
in
    Source

// fact_monthly  (complete delivery months, Jan 2007 - Aug 2015)
let
    Source = fnLoadCsv("fact_monthly.csv", {
        {"month_start", type date}, {"shipments", Int64.Type}, {"value", Currency.Type}, {"lines", Int64.Type},
        {"late", Int64.Type}, {"freight_recorded", Currency.Type}, {"value_freight_recorded", Currency.Type}})
in
    Source

// fact_forecast  (Sep 2015 - Aug 2016; three series in long format)
let
    Source = fnLoadCsv("fact_forecast.csv", {
        {"series", type text}, {"month_start", type date}, {"forecast", type number}, {"low", type number},
        {"high", type number}, {"model", type text}})
in
    Source


// Dimensions
// dim_country  (+ mix-adjusted late-rate scorecard)
let
    Source = fnLoadCsv("dim_country.csv", {
        {"country", type text}, {"region", type text}, {"scored_shipments", Int64.Type}, {"late", Int64.Type},
        {"expected_late", type number}, {"value", Currency.Type}, {"share_from_rdc", type number},
        {"median_delay_when_late", type number}, {"late_rate", type number}, {"expected_rate", type number},
        {"ci_low", type number}, {"ci_high", type number}, {"scorecard", type text}, {"scorecard_sort", Int64.Type}})
in
    Source

// dim_region_team  (region desk -> sign-in, used by the RLS role)
let
    Source = fnLoadCsv("dim_region_team.csv", {{"region", type text}, {"UPN", type text}})
in
    Source

// dim_vendor  (+ direct-drop scorecard)
let
    Source = fnLoadCsv("dim_vendor.csv", {
        {"vendor", type text}, {"shipments", Int64.Type}, {"value", Currency.Type}, {"main_route", type text},
        {"late_rate", type number}, {"ci_low", type number}, {"ci_high", type number}, {"on_exact_day", type number},
        {"scorecard", type text}, {"scorecard_sort", Int64.Type}})
in
    Source

// dim_product
let
    Source = fnLoadCsv("dim_product.csv", {
        {"product_key", Int64.Type}, {"item", type text}, {"product_group", type text}, {"sub_class", type text},
        {"molecule", type text}, {"brand", type text}, {"dosage", type text}, {"dosage_form", type text},
        {"units_per_pack", Int64.Type}, {"median_pack_price", Currency.Type}, {"kg_per_pack", type number}})
in
    Source


// Analysis tables (disconnected)
// forecast_totals
let
    Source = fnLoadCsv("forecast_totals.csv", {
        {"series", type text}, {"model", type text}, {"forecast_total", type number}, {"low", type number},
        {"high", type number}, {"last_12m_actual", type number}, {"prior_12m_actual", type number},
        {"freight_to_value_ratio_used", type number}})
in
    Source

// forecast_scores
let
    Source = fnLoadCsv("forecast_scores.csv", {
        {"series", type text}, {"model", type text}, {"wape", type number}, {"bias_pct", type number},
        {"wape_latest_origin", type number}, {"worst_origin_wape", type number}, {"origins", Int64.Type},
        {"selected", type logical}})
in
    Source

// late_model_scores
let
    Source = fnLoadCsv("late_model_scores.csv", {
        {"model", type text}, {"test_set", type text}, {"shipments", Int64.Type}, {"late_rate", type number},
        {"auc", type number}, {"avg_precision", type number}, {"brier", type number},
        {"top_decile_late_rate", type number}, {"top_decile_share_of_late", type number},
        {"mean_predicted", type number}, {"train_shipments", Int64.Type}, {"selected", type logical}})
in
    Source

// late_gains_curve
let
    Source = fnLoadCsv("late_gains_curve.csv", {
        {"model", type text}, {"share_reviewed", type number}, {"share_of_late_caught", type number}})
in
    Source

// risk_tier_validation
let
    Source = fnLoadCsv("risk_tier_validation.csv", {
        {"risk_tier", type text}, {"shipments", Int64.Type}, {"late", Int64.Type}, {"late_rate", type number},
        {"avg_score", type number}, {"avg_delay_when_late", type number}, {"share_of_shipments", type number},
        {"share_of_late", type number}})
in
    Source

// data_quality_log
let
    Source = fnLoadCsv("data_quality_log.csv", {
        {"rule_id", type text}, {"check", type text}, {"rows_affected", Int64.Type}, {"action", type text},
        {"impact", type text}})
in
    Source


// Optional: reading the RAW file directly (not used by the model)
// The file has a UTF-8 byte-order mark and CR-only line endings. Converting CR to LF before parsing makes the
// split unambiguous. Everything stays text: 'Freight Cost (USD)' and 'Weight (Kilograms)' hold
// 'See DN-304 (ID#:10589)', 'Freight Included in Commodity Cost' etc., so typing them as numbers would
// silently turn 4,126 freight values into errors.
let
    Bytes    = File.Contents("C:\PowerBI Portfolio\USAID Supply Chain\data\raw\SCMS_Delivery_History_Dataset.csv"),
    Text     = Text.FromBinary(Bytes, TextEncoding.Utf8),
    NoBom    = if Text.StartsWith(Text, Character.FromNumber(65279)) then Text.Range(Text, 1) else Text,
    LfOnly   = Text.Replace(Text.Replace(NoBom, "#(cr)#(lf)", "#(lf)"), "#(cr)", "#(lf)"),
    Parsed   = Csv.Document(LfOnly, [Delimiter = ",", QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Parsed, [PromoteAllScalars = true]),
    // Freight status the same way step 2 does it
    Status   = Table.AddColumn(Promoted, "freight_raw_status", each
                   let f = [#"Freight Cost (USD)"] in
                   if Text.StartsWith(f, "See ") then "On another line of the shipment"
                   else if f = "Freight Included in Commodity Cost" then "Included in commodity cost"
                   else if f = "Invoiced Separately" then "Invoiced separately"
                   else "Recorded", type text),
    // Which line holds the freight for a 'See ...' row: the number after 'ID#:'
    AnchorId = Table.AddColumn(Status, "freight_anchor_id", each
                   if Text.Contains([#"Freight Cost (USD)"], "ID#:")
                   then Number.From(Text.BetweenDelimiters([#"Freight Cost (USD)"], "ID#:", ")"))
                   else null, Int64.Type)
in
    AnchorId
