import re
from pathlib import Path

import pandas as pd
import pytest

import prepare_data as p


def raw_rows(*rows):
    return pd.DataFrame(rows, columns=["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price",
                                       "Customer ID", "Country"])


T = pd.Timestamp("2010-12-05 10:00")
RAW = raw_rows(
    ("536365", "85123A", "WHITE HANGING HEART", 6, T, 2.55, 17850.0, "United Kingdom"),
    ("536365", "85123A", "WHITE HANGING HEART", 6, T, 2.55, 17850.0, "United Kingdom"),     # sheet overlap copy
    ("536366", "POST", "POSTAGE", 1, T, 18.0, 12583.0, "France"),                           # fee, not a product
    ("C536379", "22197", "POPCORN HOLDER", -12, T, 0.85, 14527.0, "United Kingdom"),        # cancellation
    ("536380", "22198", "ADJUSTED", 5, T, 0.0, None, "United Kingdom"),                     # zero price
    ("536381", "22199", "GUEST ITEM", 2, T, 4.0, None, "United Kingdom"),                   # guest order
    ("536381", "22199", "GUEST ITEM", 2, T, 4.0, None, "United Kingdom"),                   # line repeated in one sheet
).assign(Sheet=["2010", "2011", "2010", "2010", "2010", "2010", "2010"])


def test_clean_separates_sales_returns_and_noise():
    sales, returns, log = p.clean(RAW)
    assert log["after_removing_duplicates"] == 5 and log["non_product_lines"] == 1
    assert log["repeated_within_a_sheet"] == 1                         # the other copy is the sheet overlap
    assert sales["Invoice"].tolist() == ["536365", "536381"]
    assert returns["Quantity"].tolist() == [12]                        # returns as positive quantities
    assert log["sales_lines_without_customer"] == 1


def test_product_codes_are_unique_for_power_bi():
    sales, returns, _ = p.clean(raw_rows(("1", "85123A", "HEART", 1, T, 1.0, 1.0, "Germany"),
                                         ("2", "85123a ", "HEART", 1, T, 1.0, 1.0, "Germany")))
    fact = p.fact(sales).assign(Description=sales["Description"].to_numpy())
    products = p.dimensions(fact, p.fact(returns).assign(Description=returns["Description"].to_numpy()))["Products"]
    assert products["StockCode"].tolist() == ["85123A"]                # Power BI treats 85123a as the same key


def test_fact_labels_guests_and_computes_revenue():
    sales, _, _ = p.clean(RAW)
    fact = p.fact(sales)
    assert fact["CustomerID"].tolist() == ["17850", "Guest"]
    assert fact["Revenue"].tolist() == [15.3, 8.0]


@pytest.mark.parametrize("code, is_product", [
    ("85123A", True), ("22197", True), ("79323P", True), ("POST", False), ("M", False), ("BANK CHARGES", False),
    ("DOT", False), ("C2", False), ("AMAZONFEE", False),
])
def test_product_code_pattern(code, is_product):
    assert bool(pd.Series([code]).str.match(p.PRODUCT_CODE).iloc[0]) is is_product


def test_dimensions_fiscal_year_and_regions():
    sales, returns, _ = p.clean(raw_rows(
        ("1", "11111", "A", 1, pd.Timestamp("2010-11-30"), 1.0, 1.0, "Germany"),
        ("2", "11111", "A", 1, pd.Timestamp("2010-12-01"), 1.0, 2.0, "Japan"),
        ("3", "11111", "A", 1, pd.Timestamp("2010-12-02"), 1.0, 1.0, "United Kingdom"),
    ))
    fact = p.fact(sales).assign(Description=sales["Description"].to_numpy())
    dims = p.dimensions(fact, p.fact(returns).assign(Description=returns["Description"].to_numpy()))
    calendar = dims["Calendar"].set_index("Date")["FiscalYear"]
    assert calendar[pd.Timestamp("2010-11-30").date()] == "FY2010" and calendar[pd.Timestamp("2010-12-01").date()] == "FY2011"
    assert dims["Countries"].set_index("Country")["Region"].to_dict() == {
        "Germany": "EU", "Japan": "Rest of world", "United Kingdom": "United Kingdom"}
    customers = dims["Customers"].set_index("CustomerID")
    assert customers.loc["1", "FirstPurchase"] == pd.Timestamp("2010-11-30").date()


def test_power_bi_model_has_the_columns_of_the_files(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(p, "raw", lambda: RAW)
    p.main()
    tables = Path(__file__).parents[1] / "powerbi/retail-sales.SemanticModel/definition/tables"
    for name in ["Sales", "Returns", "Products", "Customers", "Countries", "Calendar"]:
        model = re.findall(r"sourceColumn: (\S+)", (tables / f"{name}.tmdl").read_text(encoding="utf-8"))
        assert model == pd.read_csv(p.OUT / f"{name}.csv", nrows=0).columns.tolist(), name
