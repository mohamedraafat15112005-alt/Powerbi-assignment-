# Power BI build guide

> **The finished dashboard is already in this repo**: open `powerbi/hotel_booking_dashboard.pbix` or
> `HotelBookingDashboard.pbip`. It was generated from code (`src/powerbi/`). This guide shows how to build the
> same report by hand in Power BI Desktop, which is the best way to learn what each part does.

Target layout: [`images/dashboard_layout.png`](images/dashboard_layout.png).

**You need:** Power BI Desktop (free, Windows, from the Microsoft Store) and roughly 1–2 hours.

---

## 1. Load the data

1. **Home → Get data → Text/CSV** → pick `data/processed/fact_bookings.csv` → **Transform Data**.
2. In Power Query check the column types (icon left of each header):
   | Column | Type |
   |---|---|
   | `arrival_date`, `booking_date` | Date |
   | `adr`, `booking_value` | Decimal number |
   | `booking_id`, `lead_time`, `total_nights`, `is_canceled`, `agent` | Whole number |
   > **Numbers or dates look wrong?** Your Windows region may use a different decimal or date format.
   > Delete the *Changed Type* step, then right-click the column → **Change Type → Using Locale… → English (United States)**.
3. **Close & Apply**.
4. Repeat for `dim_date.csv` (`date` = Date) and `dim_country.csv`.

## 2. Build the model (Model view, left bar)

Delete any relationships Power BI auto-created, then drag to create exactly these:

| From (one side) | To (many side) | Active? |
|---|---|---|
| `dim_date[date]` | `fact_bookings[arrival_date]` | ✅ Active |
| `dim_date[date]` | `fact_bookings[booking_date]` | ⬜ Inactive (Power BI makes it dashed automatically) |
| `dim_country[country]` | `fact_bookings[country]` | ✅ Active |

Then:

- **Mark the date table:** select `dim_date` → *Table tools* → **Mark as date table** → column `date`.
  (Required for the `Revenue LY` / `Revenue YoY %` measures.)
- **Sort by column** (select the column → *Column tools* → **Sort by column**):
  - `dim_date[month_name]` and `dim_date[month_short]` → by `month_num`
  - `dim_date[weekday_name]` → by `weekday_num`
  - `fact_bookings[lead_time_group]` → by `lead_time_group_order`
  - `fact_bookings[stay_length_group]` → by `stay_length_group_order`
- **Map category:** `dim_country[country_name]` → *Column tools* → Data category → **Country/Region**.
- **Don't summarize:** set *Summarization = Don't summarize* on `booking_id` and `agent`.
- **Tidy up (optional):** right-click → *Hide in report view* for `*_order` columns, `fact_bookings[country]`, and `dim_country[country]`.

## 3. Add the measures

**Fast (recommended):** open **TMDL view** (left bar) → paste the whole of
[`powerbi/measures.tmdl`](../powerbi/measures.tmdl) → **Apply**.
All 19 measures appear in `fact_bookings`, already formatted and grouped into display folders.

**Manual:** *Modeling → New measure* and paste each measure from
[`powerbi/measures.dax`](../powerbi/measures.dax) one at a time. Set the format shown in each comment.

## 4. Apply the theme

**View → Themes → Browse for themes** → `powerbi/theme.json`.
This sets the colors (City Hotel = blue, Resort Hotel = orange), fonts, card borders and page background.

## 5. Build the pages

Canvas: *Format page → Canvas settings → 16:9*. Rename pages to **Overview**, **Cancellations**, **Guests & Revenue**.

### Every page: header
| Element | Visual | Field |
|---|---|---|
| Title | Text box | "Hotel Booking Demand" |
| Subtitle | Card | `Report Subtitle` (turn off the category label) |
| Slicers | Slicer (Dropdown or Tile) | `hotel`, `dim_date[year]`, plus one per page (see below) |

Make slicers apply to all pages: **View → Sync slicers** → tick every page for `hotel` and `year`.

### Page 1 – Overview  (extra slicer: `market_segment`)
| Visual | Type | Fields |
|---|---|---|
| 6 KPI cards | Card | `Total Bookings`, `Revenue`, `Avg Daily Rate`, `Cancellation Rate`, `Avg Lead Time`, `Avg Length of Stay` |
| Revenue by Month | Line chart | X: `dim_date[year_month]` · Y: `Revenue` · Legend: `hotel` |
| Bookings by Market Segment | Clustered bar | Y: `market_segment` · X: `Total Bookings` (sort descending) |
| Bookings by Arrival Month | Clustered column | X: `dim_date[month_short]` · Y: `Total Bookings` · Legend: `hotel` |
| Top 10 Countries | Clustered bar | Y: `dim_country[country_name]` · X: `Total Bookings` · Filters pane → `country_name` → *Top N* = 10 by `Total Bookings` |

### Page 2 – Cancellations  (extra slicer: `customer_type`)
| Visual | Type | Fields |
|---|---|---|
| 4 KPI cards | Card | `Canceled Bookings`, `Cancellation Rate`, `Lost Revenue`, `Confirmed Bookings` |
| Cancellation Rate by Month | Line chart | X: `dim_date[year_month]` · Y: `Cancellation Rate` · Legend: `hotel` |
| Cancellation Rate by Lead Time | Clustered column | X: `lead_time_group` · Y: `Cancellation Rate` · *Format → Columns → Color → fx → Field value → `Cancellation Rate Color`* |
| By Deposit Type | Clustered bar | Y: `deposit_type` · X: `Cancellation Rate` |
| By Market Segment | Clustered bar | Y: `market_segment` · X: `Cancellation Rate` |
| By Special Requests | Clustered column | X: `total_of_special_requests` · Y: `Cancellation Rate` |

### Page 3 – Guests & Revenue  (extra slicer: `dim_country[continent]`)
| Visual | Type | Fields |
|---|---|---|
| 4 KPI cards | Card | `Total Guests`, `Repeat Guest %`, `Avg Special Requests`, `Room Nights` |
| Bookings by Country (Top 15) | Treemap | Group: `dim_country[country_name]` · Values: `Total Bookings` · Filters pane → *Top N* = 15 |
| Average Daily Rate by Arrival Month | Line chart | X: `dim_date[month_short]` · Y: `Avg Daily Rate` · Legend: `hotel` |
| Bookings by Customer Type | Clustered bar | Y: `customer_type` · X: `Total Bookings` |
| Bookings by Meal Plan | Clustered bar | Y: `meal_plan` · X: `Total Bookings` |
| Season Summary | Matrix | Rows: `dim_date[season]` · Values: `Revenue`, `Avg Daily Rate`, `Room Nights`, `Cancellation Rate` |

### Polish checklist
- Data labels on bar/column charts; off on line charts (tooltips are enough).
- Remove axis titles where the chart title already says it.
- Align visuals: select several → *Format → Align*. Keep equal gaps.
- Turn on **Edit interactions** only if a visual should *not* filter the others.

## 6. Save & take screenshots

1. **File → Save as** → `powerbi/hotel_booking_dashboard.pbix`.
2. Screenshot each page (Win + Shift + S) and save them as
   `docs/images/overview.jpg`, `docs/images/cancellations.jpg`, `docs/images/guests_revenue.jpg`.
3. Reference them from the main `README.md`.
4. Optional: **File → Export → Export to PDF** → `docs/hotel_booking_dashboard.pdf`.

> **Want the report itself as code?** *File → Save as → Power BI project (.pbip)* saves the model as
> TMDL text and the report as JSON, so GitHub shows real diffs. If you don't see the option, enable it
> under *Options → Preview features*. You can commit the `.pbip` folder instead of, or next to, the `.pbix`.

## 7. Push to GitHub

Create an **empty** repository on github.com (no README), then in the project folder:

```bash
git init
git add .
git commit -m "Hotel booking demand: Python ETL + Power BI dashboard"
git branch -M main
git remote add origin https://github.com/<your-username>/hotel-booking-powerbi.git
git push -u origin main
```

Finally, on the repo page add a short *About* description and topics such as
`power-bi`, `dax`, `python`, `pandas`, `data-visualization`, `kaggle`.
