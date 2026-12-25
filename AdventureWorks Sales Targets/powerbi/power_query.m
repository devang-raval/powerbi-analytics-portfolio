// AdventureWorks Sales vs Target - Power Query (M)
// (The pipeline already converted the raw tab-separated files, '$' text money and long-text dates;
//  see data_quality_log. These queries load the clean CSVs.)

// Parameter: DataFolder (Text) - path to data/processed with trailing "\"
"C:\PowerBI Portfolio\AdventureWorks Sales Targets\data\processed\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]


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
// fact_sales  (57,851 order lines, Jul 2017 - May 2020)
let
    Source = fnLoadCsv("fact_sales.csv", {
        {"line_id", Int64.Type}, {"SalesOrderNumber", type text}, {"OrderDate", type date}, {"month_start", type date},
        {"fiscal_year", Int64.Type}, {"fiscal_month", Int64.Type}, {"month_in_quarter", Int64.Type},
        {"ProductKey", Int64.Type}, {"ResellerKey", Int64.Type}, {"EmployeeKey", Int64.Type},
        {"SalesTerritoryKey", Int64.Type}, {"Quantity", Int64.Type}, {"unit_price", Currency.Type},
        {"list_price", Currency.Type}, {"discount_pct", type number}, {"discount_band", type text},
        {"sales", Currency.Type}, {"cost", Currency.Type}, {"gross_margin", Currency.Type},
        {"below_cost", Int64.Type}, {"in_assigned_territory", Int64.Type}, {"discount_band_sort", Int64.Type}})
in
    Source

// fact_target  (rep-month targets, Jul 2017 - Dec 2021; the Director's row is the company target)
let
    Source = fnLoadCsv("fact_target.csv", {
        {"EmployeeKey", Int64.Type}, {"EmployeeID", Int64.Type}, {"month_start", type date}, {"target", Currency.Type},
        {"fiscal_year", Int64.Type}, {"fiscal_month", Int64.Type}, {"is_company_target", Int64.Type}})
in
    Source

// fact_sales_forecast  (company, Jun 2020 - Jun 2021, 80% range)
let
    Source = fnLoadCsv("fact_sales_forecast.csv", {
        {"month_start", type date}, {"forecast", Currency.Type}, {"low", Currency.Type}, {"high", Currency.Type},
        {"fiscal_year", Int64.Type}, {"company_target", Currency.Type}})
in
    Source

// fact_rep_forecast  (company forecast split by each rep's share of the last 12 months)
let
    Source = fnLoadCsv("fact_rep_forecast.csv", {
        {"EmployeeKey", Int64.Type}, {"month_start", type date}, {"forecast", Currency.Type}, {"fiscal_year", Int64.Type}})
in
    Source


// Dimensions
// dim_salesperson
let
    Source = fnLoadCsv("dim_salesperson.csv", {
        {"EmployeeKey", Int64.Type}, {"EmployeeID", Int64.Type}, {"Salesperson", type text}, {"Title", type text},
        {"UPN", type text}, {"role", type text}, {"fy2020_attainment", type number}, {"fy2020_tier", type text},
        {"fy2020_target_realism", type text}, {"fy2021_projected_attainment", type number},
        {"mapped_regions", type text}})
in
    Source

// dim_salesperson_security  (UPN copy used ONLY by the region-based RLS role)
let
    Source = fnLoadCsv("dim_salesperson_security.csv", {{"EmployeeKey", Int64.Type}, {"UPN", type text}})
in
    Source

// bridge_salesperson_region
let
    Source = fnLoadCsv("bridge_salesperson_region.csv", {{"EmployeeKey", Int64.Type}, {"SalesTerritoryKey", Int64.Type}})
in
    Source

// dim_region
let
    Source = fnLoadCsv("dim_region.csv", {
        {"SalesTerritoryKey", Int64.Type}, {"Region", type text}, {"Country", type text}, {"Group", type text}})
in
    Source

// dim_reseller
let
    Source = fnLoadCsv("dim_reseller.csv", {
        {"ResellerKey", Int64.Type}, {"Reseller", type text}, {"Business Type", type text}, {"City", type text},
        {"State-Province", type text}, {"Country-Region", type text}, {"first_order", type date},
        {"last_order", type date}, {"orders", Int64.Type}, {"sales", Currency.Type}, {"margin", Currency.Type},
        {"usual_gap_days", type number}, {"days_since_last", Int64.Type}, {"next_order_due", type date},
        {"abc", type text}, {"status", type text}, {"annual_run_rate", Currency.Type}, {"status_sort", Int64.Type}})
in
    Source

// dim_product
let
    Source = fnLoadCsv("dim_product.csv", {
        {"ProductKey", Int64.Type}, {"Product", type text}, {"standard_cost", Currency.Type}, {"Color", type text},
        {"Subcategory", type text}, {"Category", type text}, {"Background Color Format", type text},
        {"Font Color Format", type text}, {"list_price", Currency.Type}, {"list_margin_pct", type number},
        {"margin_tier", type text}, {"sold", Int64.Type}, {"margin_tier_sort", Int64.Type}})
in
    Source


// Analysis tables (disconnected)
// fy_landing
let
    Source = fnLoadCsv("fy_landing.csv", {
        {"fiscal_year", Int64.Type}, {"actual_to_date", Currency.Type}, {"forecast_rest", Currency.Type},
        {"landing", Currency.Type}, {"low", Currency.Type}, {"high", Currency.Type}, {"company_target", Currency.Type},
        {"projected_attainment", type number}, {"attainment_low", type number}, {"attainment_high", type number}})
in
    Source

// rep_fy_attainment
let
    Source = fnLoadCsv("rep_fy_attainment.csv", {
        {"EmployeeKey", Int64.Type}, {"fiscal_year", Int64.Type}, {"actual", Currency.Type}, {"target", Currency.Type},
        {"months", Int64.Type}, {"attainment", type number}, {"attainment_tier", type text},
        {"full_year_target", Currency.Type}, {"prev_year_actual", Currency.Type}, {"target_vs_prev_actual", type number},
        {"target_realism", type text}, {"Salesperson", type text}, {"Title", type text}})
in
    Source

// forecast_scores / forecast_backtest / target_realism / rep_fy2021_projection / data_quality_log:
// load the same way with fnLoadCsv; all columns are text, numbers or dates as named in the CSV headers.
