# Retail Sales Dashboard (Power BI)

![tests](https://github.com/sidd-24/retail-sales-powerbi/actions/workflows/tests.yml/badge.svg)

A sales, customer and product dashboard for a UK online gift retailer, built on 1 million real transactions from 2009–2011 ([UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii)). Python cleans the raw export into a star schema. Power BI holds the model, the DAX measures and the report pages.

![Overview page: key figures, revenue by month, region, country and product](docs/overview.png)

| Customers | Products and returns |
|---|---|
| ![Customers page with a heat map of repeat purchases](docs/customers.png) | ![Products page with product table, revenue concentration and return rates](docs/products.png) |

A fourth page explains the data cleaning and the definitions. The screenshots show FY2011 with German number formats, so £9.632.333 means 9.6 million pounds.

## Data model

```mermaid
erDiagram
    Sales }o--|| Calendar : Date
    Sales }o--|| Products : StockCode
    Sales }o--|| Customers : CustomerID
    Sales }o--|| Countries : Country
    Returns }o--|| Calendar : Date
    Returns }o--|| Products : StockCode
    Returns }o--|| Countries : Country
```

| Table | Rows | Content |
|---|---:|---|
| Sales | 1,003,214 | One row per invoice line, with cohort month and months since the customer's first purchase |
| Returns | 17,914 | Cancelled invoice lines |
| Products | 4,721 | Product name (most common description per code) |
| Customers | 5,852 | Country, first purchase, cohort month |
| Countries | 43 | Region: United Kingdom, EU, rest of world |
| Calendar | 739 | Day, month, week, weekday, fiscal year (December–November) |

The fiscal year runs December to November. The data starts on 1 December 2009 and ends on 9 December 2011, so calendar years would compare a full year against one with only 9 days of December.

## Data cleaning

[`prepare_data.py`](prepare_data.py) turns the raw file into the model:

| Step | Rows |
|---|---:|
| Raw lines (two yearly sheets) | 1,067,371 |
| Duplicates removed: the two sheets overlap from 1 to 9 December 2010 | −22,202 |
| Lines repeated within one sheet removed (same invoice, product, quantity, price and minute) | −12,133 |
| Postage, fees, bank charges and manual adjustments removed (not products) | −5,980 |
| Zero-price lines and stock adjustments removed | −5,928 |
| Cancellations moved to the Returns table | 17,914 |
| **Sales lines** | **1,003,214** |

The repeated lines could also be genuine second entries. Keeping them would add about £59k (0.3 %) to total revenue.

Product codes are converted to upper case. The raw data has 170 codes in two spellings (`85123A` and `85123a`). Power BI ignores case, so they would be duplicate keys and the relationship to Products couldn't be created.

23 % of sales lines have no customer ID. They are kept as "Guest", so revenue is complete, but they are left out of every customer metric.

## Measures

The 20 measures are in [`_Measures.tmdl`](powerbi/retail-sales.SemanticModel/definition/tables/_Measures.tmdl):
- **sales:** revenue, orders, average order value, units;
- **time comparisons:** prior year, year-on-year change and fiscal year to date;
- **customers:** new, returning, repeat rate, guest share and cohort retention;
- **returns:** return rate;
- **products and markets:** product rank, revenue share and the cumulative share of the best products.

## What the data shows

Every number below is computed in pandas by [`expected_values.py`](expected_values.py) with the same definitions as the DAX measures. I compared the measures in Power BI with pandas, and the results match.

| | FY2010 | FY2011 | Change |
|---|---:|---:|---:|
| Revenue | £9.40m | £9.63m | +2.5 % |
| Orders | 19,743 | 18,957 | −4.0 % |
| Average order value | £475.91 | £508.11 | +6.8 % |
| Customers | 4,239 | 4,293 | +1.3 % |
| Repeat customer rate | 66.4 % | 63.9 % | |
| Return rate | 2.6 % | 3.1 % | |

- **Growth came from bigger orders, not more orders.** Orders fell 4 % while the average order grew 7 %.
- **Revenue is concentrated in a few products.** The top 20 % of products bring 78 % of revenue (FY2011).
- **The UK is 85 % of revenue.** The largest markets abroad are the Netherlands, Ireland, Germany and France.
- **Retention drops fast.** Three months after their first purchase, a median of 20 % of a month's new customers buy again.
- **November is the peak** (£1.45m in November 2011), as customers stock up for Christmas. Most customers are gift retailers themselves.
- **One headline product is misleading.** "Medium ceramic top storage jar" appears in the top 5 by revenue because of a single huge order that was cancelled the same day. This is why the report shows returns next to revenue.

**Caveat:** in FY2010 every customer counts as "new", because the data has no history before December 2009.

## Running it

```bash
python -m venv .venv
.venv\Scripts\activate             # source .venv/bin/activate on Mac/Linux
pip install -r requirements.txt

python prepare_data.py             # downloads the data (45 MB), writes data/model/*.csv
python expected_values.py          # the numbers the report shows
pytest                             # 14 tests: cleaning rules, and that the model fits the files
```

Then open `powerbi/retail-sales.pbip` in Power BI Desktop (free, Windows only):

1. **Home → Transform data → Edit parameters:** set `DataFolder` to your own `data\model\` folder, with a backslash at the end.
2. Click **Apply changes** or **Refresh** to load the data.

[`powerbi/BUILD_GUIDE.md`](powerbi/BUILD_GUIDE.md) explains how the model and the pages are built.

## Project structure

```
prepare_data.py                      cleaning and star schema
expected_values.py                   KPIs in pandas, mirroring the DAX measures
powerbi/retail-sales.pbip            opens the report in Power BI Desktop
powerbi/retail-sales.SemanticModel/  tables, relationships, measures (text files)
powerbi/retail-sales.Report/         the four pages (text files)
powerbi/BUILD_GUIDE.md               how the report is built, with a number check
powerbi/measures.dax, theme.json     measures and theme as separate files
docs/                                screenshots
results/                             cleaning log, expected values
tests/                               cleaning rules, model columns
```
