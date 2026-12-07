# European Apparel Market Opportunity

Interactive Streamlit portfolio dashboard using Eurostat international-trade data.

## Business question
Which European markets appear most attractive for an apparel exporter?

## Recommended Eurostat extraction
Dataset: DS-059341

- Reporter: Austria, Belgium, Spain, France, Italy, Netherlands, Poland, Sweden
- Partner: World
- Product: HS61 and HS62
- Flow: Import
- Period: annual 2021–2025
- Indicators: value in EUR and quantity/net mass in kg

## Run locally
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

## Deploy
Push these files to GitHub, then create an app on Streamlit Community Cloud and set `streamlit_app.py` as the entry point.

The bundled sample CSV is synthetic demo data only. Replace it by uploading the real Eurostat extraction in the app.
