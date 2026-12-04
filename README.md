# DSE market cap

ডাটা সরাসরি ওয়েবসাইটে দেখতে preview linkগুলো ব্যবহার করুন। GitHub repository-র ভেতরে `docs/*.html` ফাইলে click করলে HTML code দেখাবে; rendered table দেখা যাবে GitHub Pages link-এ।

## Preview

- [সব preview](https://tareqimon.github.io/dse-market-cap/)
- [DSE market capitalisation](https://tareqimon.github.io/dse-market-cap/dse_market_cap.html)
- [DS30 dominance previews](https://tareqimon.github.io/dse-market-cap/)

## Files

- `dse_market_cap.csv` / `dse_market_cap.xlsx` — market-wide capitalisation history
- `data/ds30-dominance-YYYY-MM-DD.csv` / `.xlsx` — daily DS30 total and free-float dominance
- `docs/` — HTML preview pages published by GitHub Pages

GitHub Actions runs Sunday–Thursday at 15:30 Dhaka time, collects the data, and commits the updated CSV, XLSX and preview files.
