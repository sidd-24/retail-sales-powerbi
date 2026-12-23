# Building the report in Power BI Desktop

About 1–2 hours. Everything except the visuals is prepared: the cleaned tables, the measures and the theme. Every number in the finished report can be checked against [`results/expected_values.json`](../results/expected_values.json).

## 1. Data

Run `python prepare_data.py`. It writes six CSV files to `data/model/`.

In Power BI Desktop, for each file: **Home → Get data → Text/CSV → Transform data**, then set these types before loading:

| Table | Columns to check |
|---|---|
| Sales | `StockCode`, `CustomerID`, `InvoiceNo`: **Text**. `Date`, `CohortMonth`: Date. `Revenue`, `UnitPrice`: Decimal. `MonthsSinceFirst`: Whole number |
| Returns | `StockCode`, `CustomerID`, `InvoiceNo`: **Text**. `Date`: Date |
| Products | `StockCode`: **Text** |
| Customers | `CustomerID`: **Text**. `FirstPurchase`, `CohortMonth`: Date |
| Countries | as detected |
| Calendar | `Date`: Date |

`StockCode` must be text. Power BI detects "85048" as a number, which breaks codes like "79323P" and with them the product relationship.

## 2. Model

**Model view**, then create these relationships (all many-to-one, single direction):

| From | To |
|---|---|
| Sales[Date] | Calendar[Date] |
| Sales[StockCode] | Products[StockCode] |
| Sales[CustomerID] | Customers[CustomerID] |
| Sales[Country] | Countries[Country] |
| Returns[Date] | Calendar[Date] |
| Returns[StockCode] | Products[StockCode] |
| Returns[Country] | Countries[Country] |

Then:
- **Calendar:** Table tools → *Mark as date table* → `Date`.
- **Sort orders:** sort `Calendar[Month]` by `MonthNo`, and `Calendar[Weekday]` by `WeekdayNo`.
- **Hide** the key columns in the fact tables (`Sales[StockCode]`, `Sales[Country]` and so on) so report users pick from the dimensions.

Guest orders have `CustomerID = "Guest"`, which isn't in the Customers table. Power BI groups them under a blank customer; the `Customers` measure excludes them.

## 3. Measures

**Home → Enter data**, name the table `_Measures` and load it. Then add every measure from [`measures.dax`](measures.dax) with *New measure*, and hide the table's dummy column.

Formats:
- **Currency (£):** `Revenue`, `Revenue PY`, `Revenue FYTD`, `Average Order Value`, `Returned Value`.
- **Percentage, one decimal:** all `%` and `Rate` measures, plus `Revenue Share of Total` and `Cumulative Revenue Share`.

## 4. Theme

**View → Themes → Browse for themes** → [`theme.json`](theme.json).

## 5. Pages

**Page 1: Overview.** Slicer: `Calendar[FiscalYear]` (default FY2011).
- **Cards:** Revenue, Orders, Average Order Value, Customers, Return Rate. Add Revenue YoY % and Orders YoY % as reference labels.
- **Line chart:** X = `Calendar[YearMonth]`, Y = Revenue and Revenue PY.
- **Bar chart:** `Countries[Region]` × Revenue; a second one for the top 10 `Countries[Country]` excluding the United Kingdom (filter pane).
- **Bar chart:** top 10 `Products[Product]` by Revenue (filter: Top N = 10).

**Page 2: Customers.**
- **Cards:** Customers, New Customers, Repeat Customer Rate, Guest Revenue Share.
- **Clustered column chart:** `Calendar[YearMonth]` × New Customers and Returning Customers.
- **Matrix:** rows `Sales[CohortMonth]`, columns `Sales[MonthsSinceFirst]`, values `Cohort Retention %`. Add conditional formatting (background colour scale) to make the cohort heat map. Turn off totals. December 2011 has only 9 days of data, so the last value of each cohort is too low.

**Page 3: Products and returns.**
- **Table:** `Products[Product]`, Revenue, Units, Returned Value, Return Rate, Product Rank. Sort by Revenue.
- **Pareto chart:** line and clustered column chart; X = `Products[Product]` sorted by Revenue, columns = Revenue, line = Cumulative Revenue Share. Limit it to the top 200 products with a filter; the line still shows the share of all revenue.
- **Scatter:** Revenue vs Return Rate per product, to spot products that sell well but come back.

**Page 4: Data notes.** A text box with the cleaning steps and counts from [`results/cleaning_log.json`](../results/cleaning_log.json):
- duplicates removed;
- non-product lines removed;
- returns split off;
- the share of guest orders.

## 6. Check the numbers

With the slicer on FY2011, the cards must show:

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

The line of the Pareto chart must end at 45.9 % (the top 200 products). All of the top 20 % of products together bring 78 %. If a number differs, the cause is almost always a data type (StockCode or CustomerID loaded as a number) or a missing relationship.

## 7. Finish

1. Save as `powerbi/retail-sales.pbix`.
2. Export a screenshot of each page to `docs/` (`overview.png`, `customers.png`, `products.png`).
3. Replace the placeholder in the README with the screenshots.
