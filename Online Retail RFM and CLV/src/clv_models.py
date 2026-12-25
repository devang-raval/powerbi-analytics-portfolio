"""BG/NBD and Gamma-Gamma models (Fader, Hardie & Lee, 2005), fitted with scipy.

x = repeat purchases, t_x = weeks from first to last purchase, T = weeks from first purchase to the end.
"""
import numpy as np
from scipy.optimize import minimize
from scipy.special import gammaln, hyp2f1


class BGNBD:
    def fit(self, x, t_x, T):
        x, t_x, T = map(np.asarray, (x, t_x, T))

        def nll(log_params):
            r, alpha, a, b = np.exp(log_params)
            a1 = gammaln(r + x) - gammaln(r) + r * np.log(alpha)
            a2 = gammaln(a + b) + gammaln(b + x) - gammaln(b) - gammaln(a + b + x)
            a3 = -(r + x) * np.log(alpha + T)
            a4 = np.where(x > 0, np.log(a) - np.log(np.maximum(b + x - 1, 1e-10)) - (r + x) * np.log(alpha + t_x), -np.inf)
            return -(a1 + a2 + np.logaddexp(a3, a4)).sum()

        res = minimize(nll, np.log([1.0, 10.0, 1.0, 1.0]), method="Nelder-Mead",
                       options={"maxiter": 20000, "xatol": 1e-7, "fatol": 1e-7})
        self.r, self.alpha, self.a, self.b = np.exp(res.x)
        self.converged = res.success
        return self

    def p_alive(self, x, t_x, T):
        x, t_x, T = map(np.asarray, (x, t_x, T))
        r, alpha, a, b = self.r, self.alpha, self.a, self.b
        ratio = np.where(x > 0, a / (b + x - 1) * ((alpha + T) / (alpha + t_x)) ** (r + x), 0.0)
        return 1.0 / (1.0 + ratio)

    def expected_purchases(self, t, x, t_x, T):
        """Expected purchases in the next t weeks for each customer."""
        x, t_x, T = map(np.asarray, (x, t_x, T))
        r, alpha, a, b = self.r, self.alpha, self.a, self.b
        hyp = hyp2f1(r + x, b + x, a + b + x - 1, t / (alpha + T + t))
        num = (a + b + x - 1) / (a - 1) * (1 - ((alpha + T) / (alpha + T + t)) ** (r + x) * hyp)
        den = 1 + np.where(x > 0, a / (b + x - 1) * ((alpha + T) / (alpha + t_x)) ** (r + x), 0.0)
        return num / den


class GammaGamma:
    def fit(self, frequency, monetary):
        x, m = np.asarray(frequency, float), np.asarray(monetary, float)

        def nll(log_params):
            p, q, v = np.exp(log_params)
            ll = (gammaln(p * x + q) - gammaln(p * x) - gammaln(q) + q * np.log(v) + (p * x - 1) * np.log(m)
                  + p * x * np.log(x) - (p * x + q) * np.log(x * m + v))
            return -ll.sum()

        res = minimize(nll, np.log([1.0, 3.0, 100.0]), method="Nelder-Mead", options={"maxiter": 20000})
        self.p, self.q, self.v = np.exp(res.x)
        self.converged = res.success
        return self

    def expected_spend(self, frequency, monetary):
        """Expected average order value, shrunk toward the population mean for low-frequency customers."""
        x, m = np.asarray(frequency, float), np.asarray(monetary, float)
        p, q, v = self.p, self.q, self.v
        pop_mean = v * p / (q - 1)
        w = p * x / (p * x + q - 1)
        return (1 - w) * pop_mean + w * m


def rfm_summary(purchases, start, end):
    """purchases: DataFrame[customer_id, date, value] of purchase *days* within [start, end).
    Returns x, t_x, T (weeks) and mean value of repeat purchase days, like lifetimes' summary table."""
    d = purchases[(purchases["date"] >= start) & (purchases["date"] < end)]
    g = d.groupby("customer_id")
    first, last = g["date"].min(), g["date"].max()
    out = g.agg(n_days=("date", "nunique"))
    out["x"] = out["n_days"] - 1
    out["t_x"] = (last - first).dt.days / 7
    out["T"] = (end - first).dt.days / 7
    first_day = d.merge(first.rename("first"), left_on="customer_id", right_index=True)
    repeat = first_day[first_day["date"] > first_day["first"]]
    out["monetary"] = repeat.groupby("customer_id")["value"].mean()
    return out
