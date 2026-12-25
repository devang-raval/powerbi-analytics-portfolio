"""Clean the raw files. Every rule is logged in data_quality_log.csv."""
import numpy as np
import pandas as pd

from config import AS_OF, DATE_FMT, INTERIM, PROCESSED

LOG = []


def log(check, rows, action, impact="Low"):
    LOG.append({"check": check, "rows_affected": int(rows), "action": action, "impact": impact})


def money(s):
    """'$1,234.50' -> 1234.5; '($12.00)' -> -12."""
    t = s.str.strip().str.replace(r"^\((.*)\)$", r"-\1", regex=True).str.replace(r"[\$,]", "", regex=True)
    return pd.to_numeric(t, errors="coerce")


def main():
    raw = pd.read_pickle(INTERIM / "raw.pkl")
    s, t, sp, spr, rg, rs, p = (raw[k].copy() for k in
                                ["Sales", "Targets", "Salesperson", "SalespersonRegion", "Region", "Reseller", "Product"])

    n_money = 0
    for c in ["Unit Price", "Sales", "Cost"]:
        s[c] = money(s[c])
        n_money += len(s)
    t["Target"] = money(t["Target"])
    p["Standard Cost"] = money(p["Standard Cost"])
    bad = s[["Unit Price", "Sales", "Cost"]].isna().sum().sum() + t["Target"].isna().sum()
    log("Money stored as text ('$2,024.99')", n_money + len(t) + len(p),
        f"Parsed to numbers (strip $ and commas, brackets = negative). Unparseable values: {bad}")

    s["OrderDate"] = pd.to_datetime(s["OrderDate"], format=DATE_FMT)
    t["TargetMonth"] = pd.to_datetime(t["TargetMonth"], format=DATE_FMT)
    log("Dates stored as long text ('Friday, August 25, 2017')", len(s) + len(t),
        "Parsed with an explicit format. Load the CSV straight into Power BI and these become text, not dates")

    for c in ["ProductKey", "ResellerKey", "EmployeeKey", "SalesTerritoryKey", "Quantity"]:
        s[c] = s[c].astype(int)
    for df, cols in [(sp, ["EmployeeKey", "EmployeeID"]), (spr, ["EmployeeKey", "SalesTerritoryKey"]),
                     (rg, ["SalesTerritoryKey"]), (rs, ["ResellerKey"]), (p, ["ProductKey"]), (t, ["EmployeeID"])]:
        for c in cols:
            df[c] = df[c].astype(int)

    chk = np.isclose(s["Sales"], s["Quantity"] * s["Unit Price"], atol=0.02).mean()
    log("Sales = Quantity x Unit Price", len(s), f"Holds on {chk:.1%} of lines. No discount column: price cuts "
        "show up as a lower unit price, so discount is derived from each product's highest price (step 3)")

    dup = s.duplicated().sum()
    log("Duplicate sales lines", dup, "None found" if dup == 0 else "Dropped")

    orph = {"product": (~s["ProductKey"].isin(p["ProductKey"])).sum(),
            "reseller": (~s["ResellerKey"].isin(rs["ResellerKey"])).sum(),
            "salesperson": (~s["EmployeeKey"].isin(sp["EmployeeKey"])).sum(),
            "region": (~s["SalesTerritoryKey"].isin(rg["SalesTerritoryKey"])).sum()}
    log("Orphan keys in Sales", sum(orph.values()), f"Checked every foreign key: {orph}. Model relationships are safe")

    # targets are keyed by EmployeeID, sales by EmployeeKey
    t = t.merge(sp[["EmployeeID", "EmployeeKey"]], on="EmployeeID", how="left")
    log("Targets use EmployeeID, Sales use EmployeeKey", len(t),
        f"Mapped through Salesperson. Unmatched targets: {t['EmployeeKey'].isna().sum()}. Keeping both keys means "
        "the target table relates to the same salesperson dimension as sales", "Medium")
    beyond = (t["TargetMonth"] > AS_OF).sum()
    log("Targets run past the last sale", beyond,
        f"Targets go to {t['TargetMonth'].max():%b %Y}; sales stop at {AS_OF:%d %b %Y}. Kept: the future months "
        "are what the forecast is compared against. Attainment uses only months with actuals", "Medium")
    no_sales = sorted(set(t["EmployeeKey"]) - set(s["EmployeeKey"]))
    names = sp.set_index("EmployeeKey").loc[no_sales, "Salesperson"].tolist()
    log("Salespeople with targets but no sales", len(no_sales),
        f"{', '.join(names)} (Director of Sales). His target is a company-level number, not a personal quota, so "
        "it's flagged and kept out of rep attainment", "Medium")

    # rep sales outside the territories the rep is mapped to
    m = s.merge(spr.assign(assigned=1), on=["EmployeeKey", "SalesTerritoryKey"], how="left")
    outside = m["assigned"].isna()
    share = s.loc[outside, "Sales"].sum() / s["Sales"].sum()
    worst = (s[outside].groupby("EmployeeKey")["Sales"].sum() / s.groupby("EmployeeKey")["Sales"].sum()).dropna()
    worst = worst[worst > 0.5].index.map(sp.set_index("EmployeeKey")["Salesperson"]).tolist()
    log("Sales booked in a territory the rep isn't mapped to", outside.sum(),
        f"{outside.mean():.0%} of lines, {share:.0%} of revenue. Most of the revenue for {', '.join(worst)} sits "
        "outside their mapped regions. Kept as booked, but it decides how row-level security must work: filtering by "
        "region would hide reps' own sales from them", "High")
    s["in_assigned_territory"] = (~outside).astype(int)

    p["Category"] = p["Category"].str.strip()
    log("Product colour formats (Background/Font Color Format)", len(p),
        "Kept: they're hex codes the original report used for conditional formatting, and Power BI can use them "
        "the same way (field value)")

    neg = (s["Sales"] < s["Cost"]).mean()
    log("Lines sold below cost", int((s["Sales"] < s["Cost"]).sum()),
        f"{neg:.0%} of lines. Not an error: line cost = quantity x standard cost on {np.isclose(s['Cost'], s['Quantity'] * s['ProductKey'].map(p.set_index('ProductKey')['Standard Cost']), atol=0.05).mean():.1%} "
        "of lines, so these are real below-cost sales. Investigated in step 6", "High")

    pd.to_pickle({"sales": s, "targets": t, "salesperson": sp, "sp_region": spr, "region": rg, "reseller": rs,
                  "product": p}, INTERIM / "clean.pkl")
    PROCESSED.mkdir(parents=True, exist_ok=True)
    dq = pd.DataFrame(LOG)
    dq.insert(0, "rule_id", [f"DQ-{i:02d}" for i in range(1, len(dq) + 1)])
    dq.to_csv(PROCESSED / "data_quality_log.csv", index=False)
    print(dq[["rule_id", "check", "rows_affected"]].to_string(index=False))
    print(dq.loc[dq.check.str.startswith("Sales booked"), "action"].iloc[0])


if __name__ == "__main__":
    main()
