# How the report is built

The report is a Power BI Project: the model and the pages are text files, so changes are visible in Git. Built and tested with Power BI Desktop 2.161.

## 1. Open it

1. Run `python prepare_data.py`. It writes six CSV files to `data/model/`.
2. Open [`retail-sales.pbip`](retail-sales.pbip) in Power BI Desktop.
3. **Home → Transform data → Edit parameters:** set `DataFolder` to your own `data\model\` folder. The backslash at the end is needed.
4. Click **Apply changes** or **Refresh**. Loading takes about half a minute.

## 2. Model

All relationships are many-to-one with a single filter direction:

| From | To |
|---|---|
| Sales[Date] | Calendar[Date] |
| Sales[StockCode] | Products[StockCode] |
| Sales[CustomerID] | Customers[CustomerID] |
| Sales[Country] | Countries[Country] |
| Returns[Date] | Calendar[Date] |
| Returns[StockCode] | Products[StockCode] |
| Returns[Country] | Countries[Country] |

- **Column types are fixed.** `StockCode` and `CustomerID` must be text. Power BI would detect "85048" as a number, which breaks codes like "79323P" and with them the product relationship.
- **Calendar** is marked as the date table. Months and weekdays are sorted by their number, not by name.
- **Key columns** in the fact tables are hidden, so report users pick from the dimensions.
- **Guest orders** have `CustomerID = "Guest"`, which isn't in the Customers table. The customer measures leave them out.
- **Measures** are in the table `_Measures`, sorted into folders.

## 3. Pages

The fiscal year button on pages 1 to 3 is shared: choosing a year on one page changes all three.

| Page | Content |
|---|---|
| 1 Overview | Key figures, revenue by month against last year, regions, top 10 countries outside the UK, top 10 products |
| 2 Customers | Key figures, new and returning customers per month, heat map of customers who buy again |
| 3 Products and returns | Table of all products, cumulative revenue share of the top 200, revenue against return rate |
| 4 Data notes | Cleaning steps with row counts, definitions |

Two choices need an explanation:
- **The heat map ignores the fiscal year**, because it follows customers over both years. December 2011 is left out, as it has only 9 days of data.
- **The two charts on page 3 stop at 200 products.** The curve for all products took almost 5 seconds to calculate. It still shows the share of all revenue.

## 4. Check the numbers

Compare the report with this table after a change. The values come from pandas ([`results/expected_values.json`](../results/expected_values.json)).

| Measure | FY2011 | FY2010 |
|---|---:|---:|
| Revenue | £9,632,333 | £9,395,871 |
| Orders | 18,957 | 19,743 |
| Average Order Value | £508.11 | £475.91 |
| Customers | 4,293 | 4,239 |
| New Customers | 1,585 | 4,239 |
| Repeat Customer Rate | 63.9 % | 66.4 % |
| Return Rate | 3.1 % | 2.6 % |
| Guest Revenue Share | 14.6 % | 11.3 % |

The curve on page 3 must end at 45.9 % for FY2011. If a number differs, the cause is almost always a data type or a missing relationship.

## 5. Change it

Save in Power BI Desktop and commit the changed files. If you edit the text files outside Power BI Desktop, close and reopen the report, because it doesn't notice such changes.
