"""
Cleans the UCI Online Retail II data (a UK online gift retailer, Dec 2009 - Dec 2011) and
writes a star schema for Power BI to data/model/:

    Sales.csv       one row per invoice line (sales only), with cohort month and months since first purchase
    Returns.csv     cancelled invoice lines, as positive quantities
    Products.csv    one row per product (most common description)
    Customers.csv   one row per customer: country, first purchase, cohort month
    Countries.csv   country -> region
    Calendar.csv    one row per day: year, fiscal year (Dec-Nov), quarter, month, week, weekday

    python prepare_data.py
"""
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"
RAW = Path("data/online_retail_II.xlsx")
OUT = Path("data/model")
EU = {"Austria", "Belgium", "Cyprus", "Czech Republic", "Denmark", "Finland", "France", "Germany", "Greece", "Ireland",
      "EIRE", "Italy", "Lithuania", "Malta", "Netherlands", "Poland", "Portugal", "Spain", "Sweden", "European Community"}
PRODUCT_CODE = r"^\d{5}[A-Za-z]{0,2}$"     # real products; POST, M, DOT, BANK CHARGES etc. are fees and adjustments


def raw() -> pd.DataFrame:
    if not RAW.exists():
        with urllib.request.urlopen(URL) as response:
            zipfile.ZipFile(io.BytesIO(response.read())).extractall(RAW.parent)
    sheets = pd.read_excel(RAW, sheet_name=None, engine="calamine", dtype={"Invoice": str, "StockCode": str})
    return pd.concat([sheet.assign(Sheet=name) for name, sheet in sheets.items()], ignore_index=True)


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    log = {"raw_rows": len(df)}
    # Most duplicates come from the overlap of the two sheets (1-9 December 2010). The others are lines
    # repeated within one sheet: same invoice, product, quantity, price and minute.
    log["repeated_within_a_sheet"] = int(df.duplicated().sum())
    df = df.drop_duplicates([column for column in df if column != "Sheet"])
    log["after_removing_duplicates"] = len(df)
    # Power BI ignores upper and lower case, so "85123A" and "85123a" would be a duplicate key in Products
    df = df.assign(StockCode=df["StockCode"].str.strip().str.upper(), Invoice=df["Invoice"].str.strip())
    is_product = df["StockCode"].str.match(PRODUCT_CODE)
    log["non_product_lines"] = int((~is_product).sum())
    df = df[is_product]
    cancelled = df["Invoice"].str.startswith("C")
    returns = df[cancelled & (df["Quantity"] < 0)].assign(Quantity=lambda d: -d["Quantity"])
    sales = df[~cancelled & (df["Quantity"] > 0) & (df["Price"] > 0)]
    log["dropped_zero_price_or_adjustments"] = int((~cancelled).sum() - len(sales))
    log["sales_lines"], log["return_lines"] = len(sales), len(returns)
    log["sales_lines_without_customer"] = int(sales["Customer ID"].isna().sum())
    return sales, returns, log


def fact(df: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({
        "InvoiceNo": df["Invoice"], "Date": df["InvoiceDate"].dt.date, "Hour": df["InvoiceDate"].dt.hour,
        "StockCode": df["StockCode"], "CustomerID": df["Customer ID"].map(lambda v: "Guest" if pd.isna(v) else str(int(v))),
        "Country": df["Country"], "Quantity": df["Quantity"], "UnitPrice": df["Price"].round(2),
        "Revenue": (df["Quantity"] * df["Price"]).round(2),
    })


def dimensions(sales: pd.DataFrame, returns: pd.DataFrame) -> dict[str, pd.DataFrame]:
    both = pd.concat([sales, returns])
    products = (both.groupby("StockCode")["Description"].agg(lambda s: s.dropna().mode().iat[0] if s.notna().any() else "")
                .str.strip().str.capitalize().rename("Product").reset_index())
    known = sales[sales["CustomerID"] != "Guest"]
    customers = known.groupby("CustomerID").agg(Country=("Country", lambda s: s.mode().iat[0]),
                                                FirstPurchase=("Date", "min")).reset_index()
    customers["CohortMonth"] = pd.to_datetime(customers["FirstPurchase"]).dt.to_period("M").dt.to_timestamp().dt.date
    countries = pd.DataFrame({"Country": sorted(set(both["Country"]))})
    countries["Region"] = countries["Country"].map(
        lambda c: "United Kingdom" if c == "United Kingdom" else "EU" if c in EU else "Rest of world")
    days = pd.date_range(both["Date"].min(), both["Date"].max(), freq="D")
    calendar = pd.DataFrame({"Date": days.date, "Year": days.year, "Quarter": "Q" + days.quarter.astype(str),
                             "MonthNo": days.month, "Month": days.strftime("%b"), "YearMonth": days.strftime("%Y-%m"),
                             "Week": days.isocalendar().week.to_numpy(), "Weekday": days.strftime("%a"),
                             "WeekdayNo": days.day_of_week + 1, "IsWeekend": days.day_of_week >= 5})
    # the data runs 1 Dec 2009 - 9 Dec 2011, so compare December-November years: FY2010 and FY2011 are complete
    calendar["FiscalYear"] = "FY" + (days.year + (days.month == 12)).astype(str)
    return {"Products": products, "Customers": customers, "Countries": countries, "Calendar": calendar}


def main():
    sales_raw, returns_raw, log = clean(raw())
    sales, returns = fact(sales_raw), fact(returns_raw)
    # cohort columns for the retention matrix: month of the customer's first purchase, months since then
    first = pd.to_datetime(sales[sales["CustomerID"] != "Guest"].groupby("CustomerID")["Date"].min())
    cohort = sales["CustomerID"].map(first.dt.to_period("M"))
    month = pd.to_datetime(sales["Date"]).dt.to_period("M")
    sales["CohortMonth"] = cohort.dt.to_timestamp().dt.date
    sales["MonthsSinceFirst"] = [(m - c).n if pd.notna(c) else None for m, c in zip(month, cohort)]
    sales["MonthsSinceFirst"] = sales["MonthsSinceFirst"].astype("Int64")
    OUT.mkdir(parents=True, exist_ok=True)
    sales.to_csv(OUT / "Sales.csv", index=False)
    returns.to_csv(OUT / "Returns.csv", index=False)
    for name, table in dimensions(sales.assign(Description=sales_raw["Description"].to_numpy()),
                                  returns.assign(Description=returns_raw["Description"].to_numpy())).items():
        table.to_csv(OUT / f"{name}.csv", index=False)
    Path("results").mkdir(exist_ok=True)
    Path("results/cleaning_log.json").write_text(json.dumps(log, indent=2))
    print(json.dumps(log, indent=2))


if __name__ == "__main__":
    main()
