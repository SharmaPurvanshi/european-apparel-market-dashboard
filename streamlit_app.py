
import io, re
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="European Apparel Market Opportunity", page_icon="📊", layout="wide")
st.title("European Apparel Market Opportunity")
st.caption("Interactive analysis of Eurostat international trade data for HS61/HS62 apparel.")

st.markdown("""
<style>
.block-container {padding-top: 1.6rem; padding-bottom: 3rem;}
[data-testid="stMetric"] {
  background: rgba(120,120,120,0.06);
  border: 1px solid rgba(120,120,120,0.18);
  padding: 14px 16px;
  border-radius: 14px;
}
</style>
""", unsafe_allow_html=True)

def clean_col(c):
    return re.sub(r"\s+", "_", str(c).strip().upper())

def pick_col(cols, candidates):
    lookup = {clean_col(c): c for c in cols}
    for cand in candidates:
        if cand in lookup:
            return lookup[cand]
    for norm, original in lookup.items():
        for cand in candidates:
            if cand in norm or norm in cand:
                return original
    return None

def to_number(s):
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce")
    x = s.astype(str).str.strip()
    x = x.str.replace("\u00a0", "", regex=False).str.replace(" ", "", regex=False)
    x = x.str.replace(r"[^\d,.\-]", "", regex=True)
    both = x.str.contains(",", regex=False) & x.str.contains(".", regex=False)
    x.loc[both] = x.loc[both].str.replace(",", "", regex=False)
    comma_only = x.str.contains(",", regex=False) & ~x.str.contains(".", regex=False)
    x.loc[comma_only] = x.loc[comma_only].str.replace(",", ".", regex=False)
    return pd.to_numeric(x, errors="coerce")

def extract_year(v):
    m = re.search(r"(20\d{2}|19\d{2})", str(v))
    return int(m.group(1)) if m else np.nan

def read_uploaded_file(uploaded):
    raw = uploaded.getvalue()
    name = uploaded.name.lower()
    if name.endswith((".xlsx", ".xls")):
        return pd.read_excel(io.BytesIO(raw))
    last = None
    for sep in [",", ";", "\t"]:
        for enc in ["utf-8", "latin-1"]:
            try:
                df = pd.read_csv(io.BytesIO(raw), sep=sep, encoding=enc)
                if df.shape[1] > 1:
                    return df
            except Exception as e:
                last = e
    raise ValueError(f"Could not read the file. Last parser error: {last}")

def canonicalize(df):
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    reporter = pick_col(df.columns, ["REPORTER", "GEO", "DECLARANT"])
    partner = pick_col(df.columns, ["PARTNER"])
    product = pick_col(df.columns, ["PRODUCT", "HS", "COMMODITY", "CN"])
    flow = pick_col(df.columns, ["FLOW", "TRADE_FLOW"])
    period = pick_col(df.columns, ["PERIOD", "TIME_PERIOD", "TIME"])
    indicator = pick_col(df.columns, ["INDICATORS", "INDICATOR", "UNIT"])
    value = pick_col(df.columns, ["VALUE", "OBS_VALUE", "OBSERVATION_VALUE"])

    if period and value:
        out = pd.DataFrame({
            "reporter": df[reporter] if reporter else "Unknown",
            "partner": df[partner] if partner else "World",
            "product": df[product] if product else "All",
            "flow": df[flow] if flow else "Import",
            "period": df[period],
            "indicator": df[indicator] if indicator else "VALUE_EUR",
            "value": to_number(df[value]),
        })
        out["year"] = out["period"].map(extract_year)
        return out

    id_cols = [c for c in [reporter, partner, product, flow, indicator] if c]
    period_cols = [c for c in df.columns if re.search(r"(19|20)\d{2}", str(c)) and c not in id_cols]
    if period_cols:
        melted = df.melt(id_vars=id_cols, value_vars=period_cols, var_name="period", value_name="value")
        out = pd.DataFrame({
            "reporter": melted[reporter] if reporter else "Unknown",
            "partner": melted[partner] if partner else "World",
            "product": melted[product] if product else "All",
            "flow": melted[flow] if flow else "Import",
            "period": melted["period"],
            "indicator": melted[indicator] if indicator else "VALUE_EUR",
            "value": to_number(melted["value"]),
        })
        out["year"] = out["period"].map(extract_year)
        return out

    raise ValueError("Could not identify Eurostat columns automatically. Expected PERIOD+VALUE/OBS_VALUE or wide year/period columns.")

def indicator_kind(v):
    s = str(v).upper()
    if any(k in s for k in ["VALUE_EUR", "VALUE IN EURO", "EURO", "TRADE_VALUE"]):
        return "value_eur"
    if any(k in s for k in ["QUANTITY_KG", "NET_MASS", "NET MASS", "KILOGRAM", "_KG"]):
        return "kg"
    if s == "VALUE":
        return "value_eur"
    return "other"

def euro(v):
    if pd.isna(v): return "—"
    if abs(v) >= 1e9: return f"€{v/1e9:,.2f}B"
    if abs(v) >= 1e6: return f"€{v/1e6:,.1f}M"
    if abs(v) >= 1e3: return f"€{v/1e3:,.1f}K"
    return f"€{v:,.0f}"

with st.expander("About this portfolio project"):
    st.markdown("""
**Business question:** Which European markets appear most attractive for an apparel exporter?

The dashboard compares market size, historical growth and average trade value per kilogram.

The bundled sample is **illustrative demo data**. Upload your Eurostat DS-059341 extraction for real values.
""")

st.sidebar.header("Data")
uploaded = st.sidebar.file_uploader("Upload Eurostat CSV / TSV / Excel", type=["csv","tsv","txt","xlsx","xls"])

try:
    if uploaded is None:
        raw = pd.read_csv(Path(__file__).parent / "data" / "sample_eurostat_apparel.csv")
        st.warning("Demo mode: these values are illustrative. Upload your Eurostat export in the sidebar for the real analysis.")
    else:
        raw = read_uploaded_file(uploaded)
    data = canonicalize(raw)
except Exception as e:
    st.error(str(e))
    st.stop()

data = data.dropna(subset=["value"]).copy()
data["indicator_kind"] = data["indicator"].map(indicator_kind)
for c in ["reporter","partner","product","flow"]:
    data[c] = data[c].astype(str)

st.sidebar.header("Filters")
countries = sorted(data["reporter"].unique())
products = sorted(data["product"].unique())
sel_countries = st.sidebar.multiselect("Reporter country", countries, default=countries)
sel_products = st.sidebar.multiselect("Product", products, default=products)
years = sorted(int(x) for x in data["year"].dropna().unique())
yr = st.sidebar.slider("Year range", min(years), max(years), (min(years), max(years))) if years else None

f = data[data["reporter"].isin(sel_countries) & data["product"].isin(sel_products)].copy()
if yr:
    f = f[(f["year"] >= yr[0]) & (f["year"] <= yr[1])]
if f["flow"].str.contains("IMPORT", case=False, na=False).any():
    f = f[f["flow"].str.contains("IMPORT", case=False, na=False)]
if f["partner"].str.contains("WORLD", case=False, na=False).any():
    f = f[f["partner"].str.contains("WORLD", case=False, na=False)]

value_df = f[f["indicator_kind"] == "value_eur"].copy()
kg_df = f[f["indicator_kind"] == "kg"].copy()
if value_df.empty and f["indicator"].nunique() == 1:
    value_df = f.copy()
if value_df.empty:
    st.error("No trade-value indicator detected. Include Eurostat's value-in-euros indicator.")
    st.stop()

latest_year = int(value_df["year"].max())
earliest_year = int(value_df["year"].min())

latest = value_df[value_df["year"] == latest_year].groupby("reporter", as_index=False)["value"].sum()
total_market = latest["value"].sum()
top_market = latest.sort_values("value", ascending=False).iloc[0]["reporter"]

first_total = value_df[value_df["year"] == earliest_year]["value"].sum()
last_total = value_df[value_df["year"] == latest_year]["value"].sum()
growth = (last_total / first_total - 1) * 100 if first_total and latest_year != earliest_year else np.nan

avg_value_kg = np.nan
if not kg_df.empty:
    kg_latest = kg_df[kg_df["year"] == latest_year]["value"].sum()
    if kg_latest:
        avg_value_kg = last_total / kg_latest

a,b,c,d = st.columns(4)
a.metric(f"Imports ({latest_year})", euro(total_market))
b.metric(f"Growth ({earliest_year}→{latest_year})", "—" if pd.isna(growth) else f"{growth:,.1f}%")
c.metric("Largest market", top_market)
d.metric("Avg. trade value / kg", "—" if pd.isna(avg_value_kg) else f"€{avg_value_kg:,.2f}/kg")

st.divider()
left, right = st.columns(2)

with left:
    st.subheader(f"Market size by country — {latest_year}")
    market_latest = latest.sort_values("value", ascending=True)
    fig = px.bar(market_latest, x="value", y="reporter", orientation="h",
                 labels={"value":"Import value (€)","reporter":""})
    fig.update_layout(height=430, margin=dict(l=0,r=10,t=10,b=0))
    st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Import value over time")
    trend = value_df.groupby(["year","reporter"], as_index=False)["value"].sum()
    fig = px.line(trend, x="year", y="value", color="reporter", markers=True,
                  labels={"year":"Year","value":"Import value (€)","reporter":"Country"})
    fig.update_layout(height=430, margin=dict(l=0,r=10,t=10,b=0))
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Growth vs market size")
if latest_year != earliest_year:
    start = value_df[value_df["year"] == earliest_year].groupby("reporter", as_index=False)["value"].sum().rename(columns={"value":"start_value"})
    end = value_df[value_df["year"] == latest_year].groupby("reporter", as_index=False)["value"].sum().rename(columns={"value":"market_size"})
    opp = end.merge(start, on="reporter", how="left")
    opp["growth_pct"] = np.where(opp["start_value"]>0, (opp["market_size"]/opp["start_value"]-1)*100, np.nan)
    fig = px.scatter(opp, x="market_size", y="growth_pct", text="reporter", hover_name="reporter",
                     labels={"market_size":f"Import value in {latest_year} (€)",
                             "growth_pct":f"Growth {earliest_year}–{latest_year} (%)"})
    fig.update_traces(textposition="top center", marker=dict(size=13))
    fig.update_layout(height=500, margin=dict(l=0,r=10,t=10,b=0))
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Country ranking")
ranking = latest.rename(columns={"value":"latest_import_value"}).copy()
if latest_year != earliest_year:
    start = value_df[value_df["year"] == earliest_year].groupby("reporter", as_index=False)["value"].sum().rename(columns={"value":"start_value"})
    ranking = ranking.merge(start, on="reporter", how="left")
    ranking["growth_pct"] = np.where(ranking["start_value"]>0, (ranking["latest_import_value"]/ranking["start_value"]-1)*100, np.nan)
if not kg_df.empty:
    kgl = kg_df[kg_df["year"] == latest_year].groupby("reporter", as_index=False)["value"].sum().rename(columns={"value":"kg"})
    ranking = ranking.merge(kgl, on="reporter", how="left")
    ranking["eur_per_kg"] = ranking["latest_import_value"]/ranking["kg"]
ranking = ranking.sort_values("latest_import_value", ascending=False).reset_index(drop=True)
ranking.insert(0,"rank",ranking.index+1)

show = ranking[["rank","reporter","latest_import_value"] + (["growth_pct"] if "growth_pct" in ranking else []) + (["eur_per_kg"] if "eur_per_kg" in ranking else [])]
show = show.rename(columns={"rank":"Rank","reporter":"Country","latest_import_value":f"Import value {latest_year} (€)",
                            "growth_pct":f"Growth {earliest_year}–{latest_year} (%)","eur_per_kg":"Trade value / kg (€)"})
st.dataframe(show, use_container_width=True, hide_index=True)

with st.expander("Data quality & transformed data"):
    q1,q2,q3 = st.columns(3)
    q1.metric("Rows after filtering", f"{len(f):,}")
    q2.metric("Missing values", f"{int(f['value'].isna().sum()):,}")
    q3.metric("Countries", f"{f['reporter'].nunique():,}")
    st.dataframe(f, use_container_width=True, hide_index=True)
    st.download_button("Download transformed CSV", f.to_csv(index=False).encode("utf-8"),
                       "transformed_eurostat_apparel.csv", "text/csv")

st.caption("Source: Eurostat DS-059341. Trade value per kg is a proxy, not a retail selling price.")
