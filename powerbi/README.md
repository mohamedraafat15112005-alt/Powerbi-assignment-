# Power BI files

| File | What it is |
|---|---|
| `hotel_booking_dashboard.pbix` | The finished dashboard as a single file. Double-click to open in Power BI Desktop. |
| `measures.tmdl` | All 19 DAX measures as a script. In Power BI Desktop open **TMDL view**, paste it, click **Apply**. |
| `measures.dax` | The same measures, commented, for adding one at a time (*Modeling → New measure*). |
| `theme.json` | Report theme. *View → Themes → Browse for themes*. |

The same dashboard in project format (text files that Git can diff) is at the repo root:
`HotelBookingDashboard.pbip`, `HotelBookingDashboard.SemanticModel/`, `HotelBookingDashboard.Report/`.

If the report can't find the data, set **Transform data → Edit parameters → DataFolder** to the full path of
your `data\processed\` folder (ending with `\`) and click **Refresh**.
