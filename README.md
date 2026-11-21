# 🏨 Hotel Booking Demand — Power BI Dashboard

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-ETL-150458?logo=pandas&logoColor=white)
![Power BI](https://img.shields.io/badge/Power%20BI-Dashboard-F2C811?logo=powerbi&logoColor=black)
![Kaggle](https://img.shields.io/badge/Data-Kaggle-20BEFF?logo=kaggle&logoColor=white)

End-to-end analytics project on the
[Hotel Booking Demand](https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand) dataset from Kaggle
(119K bookings for two hotels in Portugal, Jul 2015 – Aug 2017):

1. **Python ETL** downloads the data from Kaggle, cleans it and models it as a star schema.
2. **Power BI** turns it into a 3-page interactive dashboard on revenue, cancellations and guests.
3. **Dashboard as code**: the report is saved as a Power BI Project (`.pbip`), so the data model (TMDL),
   the DAX measures and every page and visual (PBIR JSON) are plain text in this repo, and they are generated
   by Python scripts in [`src/powerbi/`](src/powerbi).

## 📊 Dashboard

**Overview**: bookings, revenue, average daily rate and cancellation KPIs, trends by month, segments and countries.
![Overview](docs/images/overview.jpg)

**Cancellations**: who cancels, when, and how much revenue is lost.
![Cancellations](docs/images/cancellations.jpg)

**Guests & Revenue**: where guests come from, seasonal pricing, customer types and meal plans.
![Guests & Revenue](docs/images/guests_revenue.jpg)

Every page has slicers for hotel, year and one more dimension, and all KPIs and the subtitle update with them.

## 💡 Key insights

| KPI | Value |
|---|---|
| Total bookings | 119,206 |
| Cancellation rate | 37.1% |
| Revenue (stays that happened) | €26.0M |
| Booking value lost to cancellations | €16.7M |
| Average daily rate (revenue ÷ room nights) | €102.20 |
| Avg lead time / length of stay | 104 days / 3.4 nights |

1. **Lead time is the strongest cancellation signal.** Bookings made within a week of arrival cancel 9.6% of the time;
   bookings made more than a year ahead cancel 67.7%.
2. **City Hotel cancels far more** than Resort Hotel: 41.8% vs 27.8%.
3. **Groups cancel the most (61.1%), Direct bookings the least (15.4%).**
4. **Engaged guests stay.** Bookings with no special requests cancel 47.8%; with one or more, 21.8%.
5. **Repeat guests are loyal but rare:** they cancel 14.7% (vs 37.8% for new guests) yet are only 3.1% of bookings.
6. **The resort is highly seasonal.** Resort Hotel ADR rises from €50 in January to €175 in August;
   City Hotel stays between €85 and €122 all year.
7. **Portugal is 40.7% of bookings**, and domestic bookings cancel 56.7% vs 23.6% for international guests.

**What a hotel could do with this:** ask for a deposit or re-confirmation on long-lead and group bookings,
push direct booking and a loyalty offer for repeat guests, and price the resort's shoulder months more aggressively.

> ⚠️ Non-refundable deposits show a 99.4% cancellation rate. That is counter-intuitive and probably reflects how
> agency/group blocks were recorded, so it is flagged rather than presented as a finding.

## 🗂️ Project structure

```
hotel-booking-powerbi/
├── HotelBookingDashboard.pbip          # open this in Power BI Desktop (project format)
├── HotelBookingDashboard.SemanticModel/ # data model as code: tables, M queries, relationships, DAX (TMDL)
├── HotelBookingDashboard.Report/        # report as code: 3 pages, ~40 visuals (PBIR JSON) + theme
├── powerbi/
│   ├── hotel_booking_dashboard.pbix     # same dashboard as a single .pbix file
│   ├── measures.tmdl / measures.dax     # all 19 DAX measures
│   └── theme.json                       # report theme (colors, fonts)
├── data/
│   ├── raw/                             # hotel_bookings.csv from Kaggle (git-ignored)
│   └── processed/                       # fact_bookings.csv, dim_date.csv, dim_country.csv
├── src/
│   ├── download_data.py                 # Kaggle API download (kagglehub)
│   ├── clean_data.py                    # cleaning, feature engineering, star schema
│   └── powerbi/
│       ├── build_model.py               # generates the semantic model (TMDL)
│       └── build_report.py              # generates the report pages and visuals (PBIR)
├── notebooks/01_eda.ipynb               # exploratory analysis (pandas + matplotlib)
├── tests/test_clean_data.py             # pytest unit tests for the pipeline
├── docs/
│   ├── POWERBI_GUIDE.md                 # how to build the same report by hand
│   └── images/                          # screenshots + layout plan
├── requirements.txt
└── README.md
```

## ⚙️ How to run

```bash
# 1. Set up
git clone https://github.com/<your-username>/hotel-booking-powerbi.git
cd hotel-booking-powerbi
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# 2. Get the data from Kaggle (needs a Kaggle API token, see below)
python src/download_data.py

# 3. Clean it and build the star schema
python src/clean_data.py

# 4. Run the tests
pytest
```

**Open the dashboard:** double-click `powerbi/hotel_booking_dashboard.pbix` or `HotelBookingDashboard.pbip`.
The report reads the CSVs from a folder set in the `DataFolder` parameter. If you cloned the repo somewhere else,
go to **Transform data → Edit parameters → DataFolder**, paste the full path of your `data\processed\` folder
(ending with `\`), then click **Refresh**.

**Regenerate the Power BI project from code** (after changing measures or layout):

```bash
python src/powerbi/build_model.py     # writes HotelBookingDashboard.SemanticModel/definition
python src/powerbi/build_report.py    # writes HotelBookingDashboard.Report/definition/pages
```

### Kaggle API setup
1. Sign in to kaggle.com → **Settings → API → Create New Token**.
2. Either save the downloaded `kaggle.json` to `~/.kaggle/kaggle.json`
   (Windows: `C:\Users\<you>\.kaggle\kaggle.json`), or set the token as an environment variable
   (`KAGGLE_API_TOKEN`, or `KAGGLE_USERNAME` + `KAGGLE_KEY`).
3. Never commit `kaggle.json`. It is already in `.gitignore`.

## 🧹 Data preparation

| Step | Detail |
|---|---|
| Missing values | `children` → 0 · `country` → `UNK` · `agent` → 0 (no agent) |
| Invalid rows removed (184) | bookings with 0 guests, negative ADR, one ADR outlier of €5,400, 2 rows with an undefined market segment |
| New columns | `arrival_date`, `booking_date`, `total_nights`, `total_guests`, `booking_value` (ADR × nights), `lead_time_group`, `stay_length_group`, `meal_plan`, `guest_type`, `has_kids`, `room_changed` |
| Lookups | ISO-3 country codes → country name + continent (`pycountry`) |
| Kept on purpose | 31,994 identical rows: the data has no booking ID, so identical rows can be separate rooms in the same group booking |

**Data model (star schema)**

| Table | Grain | Relationship |
|---|---|---|
| `fact_bookings` | one row per booking | — |
| `dim_date` | one row per day (2015–2017), marked as date table | `date` → `fact_bookings[arrival_date]` (active), `[booking_date]` (inactive) |
| `dim_country` | one row per country code | `country` → `fact_bookings[country]` |

**DAX highlights:** cancellation rate, revenue vs lost revenue, average daily rate as revenue ÷ room nights,
year-over-year revenue with `SAMEPERIODLASTYEAR`, bookings by booking date with `USERELATIONSHIP`,
a dynamic report subtitle, and a color measure that drives conditional formatting.
See [`powerbi/measures.dax`](powerbi/measures.dax).

## 📚 Dataset & credits

- Data: [Hotel booking demand](https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand) on Kaggle (Jesse Mostipak).
- Original source: Nuno Antonio, Ana Almeida, Luis Nunes, *Hotel booking demand datasets*, Data in Brief 22 (2019).
- Monetary values are shown in EUR (the hotels are in Portugal).
- `is_canceled` = 1 covers both cancellations and no-shows.

## 👤 Author

**[Your Name]** — [LinkedIn](https://www.linkedin.com/in/your-profile) · [GitHub](https://github.com/your-username)
