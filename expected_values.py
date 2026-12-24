"""
Computes the dashboard's KPIs in pandas, with the same definitions as the DAX measures of the
report. The results (results/expected_values.json and the table in the README) are a
checklist: after a change to the report, every card in Power BI must show these numbers.

    python expected_values.py
"""
import json
from pathlib import Path

import pandas as pd

MODEL = Path("data/model")


def load():
    read = lambda name, **kw: pd.read_csv(MODEL / f"{name}.csv", dtype={"CustomerID": str, "StockCode": str}, **kw)
    calendar = read("Calendar", parse_dates=["Date"])
    sales = read("Sales", parse_dates=["Date"]).merge(calendar[["Date", "FiscalYear", "YearMonth"]], on="Date")
    returns = read("Returns", parse_dates=["Date"]).merge(calendar[["Date", "FiscalYear"]], on="Date")
    customers = read("Customers", parse_dates=["FirstPurchase"]).merge(
        calendar[["Date", "FiscalYear"]].rename(columns={"Date": "FirstPurchase"}), on="FirstPurchase")
    countries, products = read("Countries"), read("Products")
    return sales.merge(countries, on="Country"), returns, customers, products


def kpis(sales: pd.DataFrame, returns: pd.DataFrame, customers: pd.DataFrame, year: str) -> dict:
    s, r = sales[sales["FiscalYear"] == year], returns[returns["FiscalYear"] == year]
    known = s[s["CustomerID"] != "Guest"]
    orders_per_customer = known.groupby("CustomerID")["InvoiceNo"].nunique()
    return {
        "Revenue": round(s["Revenue"].sum(), 2),
        "Orders": int(s["InvoiceNo"].nunique()),
        "Average Order Value": round(s["Revenue"].sum() / s["InvoiceNo"].nunique(), 2),
        "Units": int(s["Quantity"].sum()),
        "Customers": int(known["CustomerID"].nunique()),
        "New Customers": int((customers["FiscalYear"] == year).sum()),
        "Repeat Customer Rate": round(float((orders_per_customer >= 2).mean()), 4),
        "Return Rate": round(r["Revenue"].sum() / s["Revenue"].sum(), 4),
        "Guest Revenue Share": round(s.loc[s["CustomerID"] == "Guest", "Revenue"].sum() / s["Revenue"].sum(), 4),
    }


def main():
    sales, returns, customers, products = load()
    years = {year: kpis(sales, returns, customers, year) for year in ["FY2010", "FY2011"]}
    yoy = {k: round(years["FY2011"][k] / years["FY2010"][k] - 1, 4) for k in ["Revenue", "Orders", "Average Order Value", "Customers"]}
    fy11 = sales[sales["FiscalYear"] == "FY2011"]
    by_product = fy11.groupby("StockCode")["Revenue"].sum().sort_values(ascending=False)
    top20 = by_product.head(int(len(by_product) * 0.2)).sum() / by_product.sum()
    # the visuals group by product name, and the Pareto chart shows the top 200
    by_name = fy11.merge(products, on="StockCode").groupby("Product")["Revenue"].sum()
    monthly = sales.groupby("YearMonth")["Revenue"].sum()
    cohorts = sales[sales["MonthsSinceFirst"].notna() & (sales["YearMonth"] < "2011-12")]     # December 2011 has only 9 days
    cohort_size = cohorts[cohorts["MonthsSinceFirst"] == 0].groupby("CohortMonth")["CustomerID"].nunique()
    month3 = cohorts[cohorts["MonthsSinceFirst"] == 3].groupby("CohortMonth")["CustomerID"].nunique() / cohort_size
    result = {
        "fiscal_years": years, "yoy_FY2011_vs_FY2010": yoy,
        "region_share_FY2011": (fy11.groupby("Region")["Revenue"].sum() / fy11["Revenue"].sum()).round(4).to_dict(),
        "top_countries_outside_UK_FY2011": fy11[fy11["Country"] != "United Kingdom"].groupby("Country")["Revenue"].sum()
            .nlargest(5).round(0).to_dict(),
        "top_products_FY2011": {products.set_index("StockCode")["Product"].get(code, code): round(v, 0)
                                for code, v in by_product.head(5).items()},
        "revenue_share_top_20pct_products_FY2011": round(float(top20), 4),
        "revenue_share_top_200_product_names_FY2011": round(float(by_name.nlargest(200).sum() / by_name.sum()), 4),
        "best_month": {"month": monthly.idxmax(), "revenue": round(float(monthly.max()), 0)},
        "month_3_retention_first_cohort": round(float(month3.iloc[0]), 4),
        "month_3_retention_median_cohort": round(float(month3.median()), 4),
    }
    Path("results").mkdir(exist_ok=True)
    Path("results/expected_values.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
