"""RFM segment, activity status and CLV tier per customer; ABC class and return flag per product.

BG/NBD gives every one-time buyer P(alive) = 1, so those are labelled on recency instead.
"""
import numpy as np
import pandas as pd

from clv_models import BGNBD, rfm_summary
from config import CLV_HOLDOUT_START, INTERIM, PROCESSED, SNAPSHOT_DATE

SEGMENT_GRID = {  # (R score, F score) -> segment
    **{(5, f): "Champions" for f in (4, 5)}, **{(4, f): "Loyal" for f in (4, 5)}, **{(3, f): "Loyal" for f in (4, 5)},
    **{(r, f): "Potential Loyalist" for r in (4, 5) for f in (2, 3)},
    (5, 1): "New Customers", (4, 1): "Promising", (3, 3): "Need Attention",
    **{(3, f): "About to Sleep" for f in (1, 2)},
    **{(r, f): "At Risk" for r in (1, 2) for f in (3, 4)}, **{(r, 5): "Can't Lose Them" for r in (1, 2)},
    **{(2, f): "Hibernating" for f in (1, 2)}, **{(1, f): "Lost" for f in (1, 2)},
}
SEGMENT_ORDER = ["Champions", "Loyal", "Potential Loyalist", "New Customers", "Promising", "Need Attention",
                 "About to Sleep", "At Risk", "Can't Lose Them", "Hibernating", "Lost"]


def quintile(s, ascending=True):
    """1-5 score; rank first so heavy ties (e.g. 1,500 one-order customers) still split into fives."""
    r = s.rank(method="first", ascending=ascending)
    return pd.qcut(r, 5, labels=[1, 2, 3, 4, 5]).astype(int)


def activity_status(x, p_alive, recency, avg_gap, use_rule=True):
    """Model first, then a sanity cap: BG/NBD stays optimistic about irregular buyers (customers silent for a
    year still average P(alive) 0.57 here), so a repeat buyer who has gone quiet for over a year, or for more
    than 3x their own usual gap (and 180+ days), can't be called Active."""
    one_time = x.fillna(0) == 0
    status = np.select([one_time & (recency <= 90), one_time, p_alive >= 0.7, p_alive >= 0.3],
                       ["New (one order so far)", "Lapsed one-time buyer", "Active", "Slipping"], "Likely churned")
    if use_rule:
        overdue = ~one_time & (recency > np.maximum(180, 3 * avg_gap))
        status = np.where(~one_time & (recency > 365), "Likely churned",
                          np.where(overdue & (status == "Active"), "Slipping", status))
    return status


def validate_activity(pdays):
    """Label customers as of 10 Jun 2011 with a model fitted only on data before then, and check who actually
    bought again in the following 26 weeks - for the model-only label and the model + rule label."""
    cut, end = pd.Timestamp(CLV_HOLDOUT_START), pd.Timestamp(SNAPSHOT_DATE)
    cal = rfm_summary(pdays, pdays["date"].min(), cut)
    bg = BGNBD().fit(cal["x"], cal["t_x"], cal["T"])
    cal["p_alive"] = bg.p_alive(cal["x"], cal["t_x"], cal["T"])
    cal["recency"] = (cal["T"] - cal["t_x"]) * 7
    cal["avg_gap"] = np.where(cal["x"] > 0, cal["t_x"] * 7 / cal["x"].clip(lower=1), np.nan)
    bought = set(pdays[(pdays["date"] >= cut) & (pdays["date"] < end)]["customer_id"])
    cal["bought_again"] = cal.index.isin(bought)
    rows = []
    for name, rule in [("BG/NBD P(alive) only", False), ("BG/NBD + recency rule", True)]:
        lab = activity_status(cal["x"], cal["p_alive"], cal["recency"], cal["avg_gap"], use_rule=rule)
        g = cal.assign(status=lab).groupby("status")["bought_again"].agg(["size", "mean"]).reset_index()
        g.insert(0, "method", name)
        rows.append(g.rename(columns={"size": "customers", "mean": "bought_in_next_26_weeks"}))
    out = pd.concat(rows)
    print(out.round(3).to_string(index=False))
    return out


def customer_labels(c, clv):
    c = c.merge(clv[["customer_id", "x", "t_x", "p_alive", "exp_purchases_26w", "exp_order_value", "clv_6m", "clv_12m"]],
                on="customer_id", how="left")
    c["avg_gap_days"] = np.where(c["x"] > 0, c["t_x"] * 7 / c["x"].clip(lower=1), np.nan)
    c["r_score"] = quintile(c["recency_days"], ascending=False)   # recent = high
    c["f_score"] = quintile(c["orders"])
    c["m_score"] = quintile(c["net_sales"])
    c["rfm_code"] = c["r_score"].astype(str) + c["f_score"].astype(str) + c["m_score"].astype(str)
    c["rfm_segment"] = [SEGMENT_GRID[(r, f)] for r, f in zip(c["r_score"], c["f_score"])]
    c["segment_order"] = c["rfm_segment"].map({s: i for i, s in enumerate(SEGMENT_ORDER, start=1)})

    c["activity_status"] = activity_status(c["x"], c["p_alive"], c["recency_days"], c["avg_gap_days"])
    rank = c["clv_12m"].rank(ascending=False, method="first") / len(c)
    c["clv_tier"] = np.select([rank <= 0.10, rank <= 0.30], ["Top 10%", "Next 20%"], "Remaining 70%")
    return c


def product_labels(lines):
    s = lines[lines["line_type"] == "Sale"]
    r = lines[lines["line_type"] == "Cancellation"]
    p = s.groupby("stock_code").agg(description=("description", "first"), sales_value=("line_value", "sum"),
                                    units=("quantity", "sum"), orders=("invoice", "nunique"),
                                    customers=("customer_id", "nunique"), avg_price=("unit_price", "median"),
                                    first_sold=("invoice_ts", "min"), last_sold=("invoice_ts", "max"))
    p["returns_value"] = -r.groupby("stock_code")["line_value"].sum().reindex(p.index).fillna(0)
    p["return_rate"] = (p["returns_value"] / p["sales_value"]).clip(lower=0)
    p = p.sort_values("sales_value", ascending=False)
    cum = p["sales_value"].cumsum() / p["sales_value"].sum()
    p["abc_class"] = np.select([cum <= 0.80, cum <= 0.95], ["A", "B"], "C")
    p["high_return_flag"] = (p["return_rate"] > 0.05) & (p["returns_value"] >= 500)
    return p.reset_index()


def main():
    c = pd.read_pickle(INTERIM / "customer_features.pkl")
    clv = pd.read_pickle(INTERIM / "clv.pkl")
    lines = pd.read_pickle(INTERIM / "clean_lines.pkl")
    cust = customer_labels(c, clv)
    s = lines[(lines["line_type"] == "Sale") & lines["customer_id"].notna()]
    pdays = s.assign(date=s["invoice_ts"].dt.normalize()).groupby(["customer_id", "date"])["line_value"].sum()
    validate_activity(pdays.rename("value").reset_index()).to_csv(PROCESSED / "activity_status_validation.csv",
                                                                   index=False)
    prod = product_labels(lines)
    cust.to_pickle(INTERIM / "customers_labelled.pkl")
    prod.to_pickle(INTERIM / "products_labelled.pkl")
    seg = cust.groupby("rfm_segment").agg(customers=("customer_id", "size"), net_sales=("net_sales", "sum"),
                                         clv_12m=("clv_12m", "sum")).reindex(SEGMENT_ORDER)
    seg["share_customers"] = seg["customers"] / seg["customers"].sum()
    seg["share_sales"] = seg["net_sales"] / seg["net_sales"].sum()
    print(seg.round(3).to_string())
    print(cust["activity_status"].value_counts().to_string())
    print(prod["abc_class"].value_counts().to_dict(), "high-return products:", int(prod["high_return_flag"].sum()))


if __name__ == "__main__":
    main()
