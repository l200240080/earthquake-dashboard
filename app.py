import streamlit as st
import pandas as pd
import plotly.express as px

# =========================
# KONFIGURASI DASHBOARD
# =========================

st.set_page_config(
    page_title="Earthquake Analytics Dashboard",
    page_icon="🌍",
    layout="wide"
)

# =========================
# KONEKSI SUPABASE
# =========================

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

@st.cache_resource
def get_engine():

    cfg = st.secrets["supabase"]

    connection_url = URL.create(
        drivername="postgresql+psycopg2",
        username=cfg["user"],
        password=cfg["password"],
        host=cfg["host"],
        port=int(cfg["port"]),
        database=cfg["database"],
        query={"sslmode": "require"}
    )

    return create_engine(
        connection_url,
        pool_pre_ping=True
    )


# =========================
# MEMBACA DATA SUPABASE
# =========================

@st.cache_data(ttl=300)
def load_data():

    query = """
        SELECT
            event_id,
            event_time_utc,
            magnitude AS mag,
            depth_km,
            latitude,
            longitude,
            place,
            region AS location_region,
            event_type
        FROM fact_earthquake
        ORDER BY event_time_utc DESC
    """

    engine = get_engine()

    with engine.connect() as connection:
        df = pd.read_sql_query(
            text(query),
            connection
        )

    # Normalisasi tipe data
    df["mag"] = pd.to_numeric(
        df["mag"], errors="coerce"
    )

    df["depth_km"] = pd.to_numeric(
        df["depth_km"], errors="coerce"
    )

    df["latitude"] = pd.to_numeric(
        df["latitude"], errors="coerce"
    )

    df["longitude"] = pd.to_numeric(
        df["longitude"], errors="coerce"
    )

    # Konversi waktu UTC
    df["datetime"] = pd.to_datetime(
        df["event_time_utc"],
        utc=True,
        errors="coerce"
    )

    df["date"] = df["datetime"].dt.date

    return df


# =========================
# LOAD DATA
# =========================

try:
    df = load_data()

    if df.empty:
        st.warning(
            "Tabel fact_earthquake belum memiliki data."
        )
        st.stop()

except Exception as e:
    st.error("Gagal mengambil data dari Supabase.")
    st.exception(e)
    st.stop()

# =========================
# JUDUL DASHBOARD
# =========================

st.title("🌍 Earthquake Monitoring Dashboard")

st.write(
    "Dashboard interaktif untuk menganalisis "
    "data kejadian gempa bumi berdasarkan dataset USGS."
)

st.divider()

# =========================
# SIDEBAR FILTER
# =========================

st.sidebar.header("Filter Data")

event_types = sorted(
    df["event_type"].dropna().unique().tolist()
)

selected_events = st.sidebar.multiselect(
    "Jenis Kejadian",
    event_types,
    default=event_types
)

min_mag = float(df["mag"].min())
max_mag = float(df["mag"].max())

mag_range = st.sidebar.slider(
    "Rentang Magnitudo",
    min_value=min_mag,
    max_value=max_mag,
    value=(min_mag, max_mag)
)

start_date = st.sidebar.date_input(
    "Tanggal Mulai",
    value=df["date"].min()
)

end_date = st.sidebar.date_input(
    "Tanggal Akhir",
    value=df["date"].max()
)

regions = sorted(
    df["location_region"].dropna().unique().tolist()
)

selected_regions = st.sidebar.multiselect(
    "Wilayah",
    regions,
    default=[]
)

# =========================
# FILTER DATA
# =========================

filtered = df[
    (df["event_type"].isin(selected_events)) &
    (df["mag"].between(mag_range[0], mag_range[1])) &
    (df["date"] >= start_date) &
    (df["date"] <= end_date)
].copy()

if selected_regions:
    filtered = filtered[
        filtered["location_region"].isin(selected_regions)
    ]

# =========================
# STATISTIK
# =========================

st.subheader("Ringkasan Statistik")

col1, col2, col3, col4 = st.columns(4)

total_events = len(filtered)

average_mag = filtered["mag"].mean()

max_magnitude = filtered["mag"].max()

average_depth = filtered["depth_km"].mean()

col1.metric("Total Kejadian", f"{total_events:,}")

col2.metric(
    "Rata-rata Magnitudo",
    f"{average_mag:.2f}" if pd.notna(average_mag) else "-"
)

col3.metric(
    "Magnitudo Tertinggi",
    f"{max_magnitude:.2f}" if pd.notna(max_magnitude) else "-"
)

col4.metric(
    "Rata-rata Kedalaman",
    f"{average_depth:.2f} km" if pd.notna(average_depth) else "-"
)

st.divider()

# =========================
# GRAFIK
# =========================

if filtered.empty:
    st.warning("Tidak ada data yang sesuai dengan filter.")
else:

    st.subheader("Analisis Kejadian")

    col1, col2 = st.columns(2)

    with col1:
        fig_mag = px.histogram(
            filtered.dropna(subset=["mag"]),
            x="mag",
            nbins=20,
            title="Distribusi Magnitudo",
            labels={"mag": "Magnitudo", "count": "Jumlah Kejadian"}
        )

        st.plotly_chart(fig_mag, use_container_width=True)

    with col2:
        daily = (
            filtered.groupby("date")
            .size()
            .reset_index(name="total")
        )

        fig_daily = px.line(
            daily,
            x="date",
            y="total",
            markers=True,
            title="Jumlah Kejadian per Hari",
            labels={
                "date": "Tanggal",
                "total": "Jumlah Kejadian"
            }
        )

        st.plotly_chart(fig_daily, use_container_width=True)

    # =========================
    # KEDALAMAN GEMPA
    # =========================

    col3, col4 = st.columns(2)

    with col3:
        fig_depth = px.scatter(
            filtered.dropna(subset=["mag", "depth_km"]),
            x="mag",
            y="depth_km",
            color="event_type",
            title="Magnitudo Berdasarkan Kedalaman",
            labels={
                "mag": "Magnitudo",
                "depth_km": "Kedalaman (km)"
            }
        )

        st.plotly_chart(fig_depth, use_container_width=True)

    with col4:
        region_data = (
            filtered["location_region"]
            .fillna("Tidak diketahui")
            .value_counts()
            .head(10)
            .reset_index()
        )

        region_data.columns = ["Wilayah", "Jumlah"]

        fig_region = px.bar(
            region_data,
            x="Jumlah",
            y="Wilayah",
            orientation="h",
            title="10 Wilayah dengan Kejadian Terbanyak"
        )

        fig_region.update_layout(yaxis={"categoryorder": "total ascending"})

        st.plotly_chart(fig_region, use_container_width=True)

    # =========================
    # PETA PERSEBARAN
    # =========================

    st.subheader("Peta Persebaran Kejadian")

    map_data = filtered.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    if not map_data.empty:

        map_data["ukuran"] = (
            map_data["mag"].fillna(0).clip(lower=0.1)
        )

        fig_map = px.scatter_map(
            map_data,
            lat="latitude",
            lon="longitude",
            color="mag",
            size="ukuran",
            hover_name="place",
            hover_data=["mag", "depth_km", "event_type"],
            color_continuous_scale="Turbo",
            size_max=12,
            zoom=1,
            title="Lokasi Kejadian Berdasarkan Koordinat"
        )

        fig_map.update_layout(
            map_style="open-street-map",
            height=600
        )

        st.plotly_chart(fig_map, use_container_width=True)

    # =========================
    # TABEL DATA
    # =========================

    st.subheader("Detail Data Kejadian")

    display_columns = [
        "event_id",
        "datetime",
        "mag",
        "place",
        "depth_km",
        "latitude",
        "longitude",
        "event_type",
        "location_region"
    ]

    st.dataframe(
        filtered[display_columns],
        use_container_width=True,
        hide_index=True
    )

    csv = filtered.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download Data Hasil Filter",
        data=csv,
        file_name="earthquake_filtered.csv",
        mime="text/csv"
    )

st.caption("Data sumber: USGS Earthquake Catalog")
