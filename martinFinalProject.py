"""
Name: Sam Martin
Section: CS230-5
URL:  

Description:
    This program is an interactive web app that lets users explore a dataset of
    57,000+ airports worldwide. It has three pages: an Overview with a bar chart
    of airport types by continent, an Elevation Explorer with a map showing airports
    filtered by elevation, and a Country Rankings page with bar and pie charts
    showing which countries have the most airports.
"""

import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import pydeck as pdk

# Page setup
st.set_page_config(page_title="World Airport Explorer", page_icon="✈️", layout="wide")


#  Load and clean data
@st.cache_data  # caches the result so it doesn't reload every time the page updates
def load_data():
    # Read both CSV files
    airports = pd.read_csv("airport-codes.csv", low_memory=False, keep_default_na=False)
    iso = pd.read_csv("wikipedia-iso-country-codes.csv")

    # Drop rows with no coordinates
    airports = airports[airports["coordinates"].notna()].copy()

    # #[LAMBDA] — split the coordinates string "lon, lat" into two separate columns
    airports["longitude"] = airports["coordinates"].apply(
        lambda c: float(c.split(",")[0].strip())
    )
    airports["latitude"] = airports["coordinates"].apply(
        lambda c: float(c.split(",")[1].strip())
    )

    # #[COLUMNS] — drop the original coordinates column since we no longer need it
    airports = airports.drop(columns=["coordinates"])

    # Clean up elevation
    airports["elevation_ft"] = pd.to_numeric(airports["elevation_ft"], errors="coerce")
    airports = airports.dropna(subset=["elevation_ft", "latitude", "longitude"])

    # Rename the ISO file column so it matches the airport file
    iso = iso.rename(columns={
        "Alpha-2 code": "iso_country",
        "English short name lower case": "country_name"
    })

    # Merge to add full country names to the airport data
    airports = airports.merge(iso[["iso_country", "country_name"]], on="iso_country", how="left")
    airports["country_name"] = airports["country_name"].fillna(airports["iso_country"])

    return airports


# Filter function  #[FUNC2P]  #[FUNCRETURN2] 
def filter_airports(df, continent="All", airport_types=None, elev_min=-1500, elev_max=15000):
    """
    Filter the airport DataFrame by continent, type, and elevation range.
    continent and airport_types have default values (#[FUNC2P]).
    Returns both the filtered DataFrame and a summary dict (#[FUNCRETURN2]).
    """
    filtered = df.copy()

    # #[FILTER1] — filter by continent (one condition)
    if continent != "All":
        filtered = filtered[filtered["continent"] == continent]

    # #[FILTER2] — filter by type AND elevation at the same time (two conditions)
    if airport_types:
        filtered = filtered[
            (filtered["type"].isin(airport_types)) &
            (filtered["elevation_ft"] >= elev_min) &
            (filtered["elevation_ft"] <= elev_max)
        ]
    else:
        filtered = filtered[
            (filtered["elevation_ft"] >= elev_min) &
            (filtered["elevation_ft"] <= elev_max)
        ]

    # Build a summary dictionary of useful stats
    count = len(filtered)
    avg_elev = round(filtered["elevation_ft"].mean(), 1) if count > 0 else 0

    # #[MAXMIN] — find the highest airport in the filtered results
    highest = filtered.loc[filtered["elevation_ft"].idxmax(), "name"] if count > 0 else "N/A"

    summary = {"count": count, "avg_elevation": avg_elev, "highest": highest}

    return filtered, summary   # #[FUNCRETURN2] — returns two values


#  Load data (called in multiple places → #[FUNCCALL2]) 
df = load_data()


#  Sidebar navigation  #[ST3] 
st.sidebar.title("✈️ World Airport Explorer")
st.sidebar.markdown("CS230 Final Project")
st.sidebar.markdown("---")

page = st.sidebar.radio("Go to:", ["Overview", "Elevation Explorer", "Country Rankings"])

st.sidebar.markdown("---")
st.sidebar.markdown(f"**Total airports loaded:** {len(df):,}")



# PAGE 1 — OVERVIEW

if page == "Overview":
    st.title("✈️ World Airport Explorer — Overview")
    st.write(
        "This app lets you explore over 57,000 airports worldwide. "
        "Use the sidebar to navigate between pages. "
        "Below you can see how airport types are distributed across continents."
    )

    st.markdown("---")

    # Quick stats row
    col1, col2, col3 = st.columns(3)
    col1.metric("Total Airports", f"{len(df):,}")
    col2.metric("Countries", df["iso_country"].nunique())
    col3.metric("Highest Elevation (ft)", f"{int(df['elevation_ft'].max()):,}")  # #[MAXMIN]

    st.markdown("---")
    st.subheader("Airport Type Distribution by Continent")
    st.write("Select a continent from the dropdown to filter the chart.")

    # #[ST1] — dropdown widget
    continent_options = ["All"] + sorted(df["continent"].dropna().unique().tolist())
    chosen_continent = st.selectbox("Select a Continent:", continent_options)

    # Call filter_airports — second call satisfies #[FUNCCALL2]
    filtered_df, summary = filter_airports(df, continent=chosen_continent)

    # #[PIVOTTABLE] — count airports by type
    pivot = filtered_df.pivot_table(index="type", aggfunc="size").reset_index()
    pivot.columns = ["type", "count"]
    pivot = pivot.sort_values("count", ascending=False)  # #[SORT]

    # #[CHART1] — bar chart with custom labels, colors, and annotations
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.bar(pivot["type"], pivot["count"], color="steelblue", edgecolor="white")
    ax.set_title(f"Airport Types — {chosen_continent}", fontsize=14, fontweight="bold")
    ax.set_xlabel("Airport Type")
    ax.set_ylabel("Number of Airports")
    ax.tick_params(axis="x", rotation=25)
    max_val = pivot["count"].max()
    for bar in ax.patches:
     ax.text(
        bar.get_x() + bar.get_width() / 2,
        bar.get_height() + max_val * 0.02,
        f"{int(bar.get_height()):,}",
        ha="center", va="bottom", fontsize=8
    )
    st.pyplot(fig)
    plt.close(fig)

    st.write(f"**Airports shown:** {summary['count']:,} | "
             f"**Avg elevation:** {summary['avg_elevation']:,} ft | "
             f"**Highest airport:** {summary['highest']}")



# PAGE 2 — ELEVATION EXPLORER

elif page == "Elevation Explorer":
    st.title("🗺️ Airport Elevation Explorer")
    st.write(
        "Use the slider to set an elevation range, then see which airports "
        "around the world fall within that range on the map below. "
        "Try setting a high minimum to find airports in the Andes or Himalayas!"
    )

    # #[ST2] — double-ended slider for elevation range
    elev_min, elev_max = st.slider(
        "Elevation Range (feet):",
        min_value=int(df["elevation_ft"].min()),
        max_value=int(df["elevation_ft"].max()),
        value=(8000, int(df["elevation_ft"].max())),
        step=500
    )

    # Filter data using the function (another call satisfies #[FUNCCALL2])
    map_df, summary = filter_airports(df, elev_min=elev_min, elev_max=elev_max)

    col1, col2, col3 = st.columns(3)
    col1.metric("Airports in Range", f"{summary['count']:,}")
    col2.metric("Average Elevation", f"{summary['avg_elevation']:,} ft")
    col3.metric("Highest Airport", summary["highest"])

    if len(map_df) == 0:
        st.warning("No airports in this range. Try widening the slider.")
    else:
        # #[LISTCOMP] — build a color list based on each airport's type
        type_to_color = {
            "large_airport":  [230, 57, 70],
            "medium_airport": [69, 123, 157],
            "small_airport":  [77, 175, 74],
            "heliport":       [255, 165, 0],
        }
        map_df = map_df.copy()
        map_df["color"] = [
            type_to_color.get(t, [150, 150, 150]) for t in map_df["type"]
        ]  # #[LISTCOMP]

        # #[MAP] — PyDeck map with tooltips and colored dots
        layer = pdk.Layer(
            "ScatterplotLayer",
            data=map_df[["latitude", "longitude", "name", "country_name",
                          "elevation_ft", "type", "color"]],
            get_position="[longitude, latitude]",
            get_color="color",
            get_radius=15000,
            pickable=True,
            opacity=0.8,
        )

        view = pdk.ViewState(latitude=20, longitude=0, zoom=1.5)

        tooltip = {
            "html": "<b>{name}</b><br>Country: {country_name}<br>Elevation: {elevation_ft} ft<br>Type: {type}",
            "style": {"backgroundColor": "navy", "color": "white", "padding": "8px"}
        }

        st.pydeck_chart(pdk.Deck(layers=[layer], initial_view_state=view, tooltip=tooltip))

        # Table sorted by elevation  #[SORT]
        st.subheader("Top 15 Highest Airports in Selection")
        top_table = (
            map_df[["name", "country_name", "elevation_ft", "type"]]
            .sort_values("elevation_ft", ascending=False)  # #[SORT]
            .head(15)
            .reset_index(drop=True)
        )
        top_table.columns = ["Airport", "Country", "Elevation (ft)", "Type"]
        st.dataframe(top_table, use_container_width=True)



# PAGE 3 — COUNTRY RANKINGS

elif page == "Country Rankings":
    st.title("🏆 Country Rankings by Airport Count")
    st.write(
        "Which countries have the most airports? "
        "Choose the airport types you want to include and how many countries to show."
    )

    # #[ST1] — multi-select for airport types
    all_types = sorted(df["type"].dropna().unique().tolist())
    chosen_types = st.multiselect(
        "Select Airport Types:",
        options=all_types,
        default=["large_airport", "medium_airport", "small_airport"],
        format_func=lambda x: x.replace("_", " ").title()
    )

    # #[ST2] — slider for how many top countries to show
    top_n = st.slider("Number of Countries to Show:", min_value=5, max_value=30, value=10)

    if not chosen_types:
        st.warning("Please select at least one airport type.")
    else:
        # Filter using our function
        ranked_df, _ = filter_airports(df, airport_types=chosen_types)

        # Count airports per country and take top N
        country_counts = (
            ranked_df.groupby("country_name")
            .size()
            .reset_index(name="count")
            .sort_values("count", ascending=False)  # #[SORT]
            .head(top_n)
        )

        # #[ITERLOOP] — loop through rows to build a dictionary
        display_dict = {}
        for _, row in country_counts.iterrows():   # #[ITERLOOP]
            display_dict[row["country_name"]] = row["count"]

        # #[DICTMETHOD] — use .keys() and .values() to pull out the data
        countries = list(display_dict.keys())    # #[DICTMETHOD]
        counts = list(display_dict.values())     # #[DICTMETHOD]

        # #[CHART2] — horizontal bar chart (different type from CHART1 which was vertical)
        st.subheader(f"Top {top_n} Countries by Airport Count")
        fig2, ax2 = plt.subplots(figsize=(9, max(4, top_n * 0.4)))
        ax2.barh(countries[::-1], counts[::-1], color="coral", edgecolor="white")
        ax2.set_title(f"Top {top_n} Countries — Airport Count", fontsize=13, fontweight="bold")
        ax2.set_xlabel("Number of Airports")
        for i, v in enumerate(counts[::-1]):
            ax2.text(v + max(counts) * 0.01, i, f"{v:,}", va="center", fontsize=8)
        st.pyplot(fig2)
        plt.close(fig2)

        # Pie chart
        st.subheader("Share of Global Airports — Top 10 vs Rest of World")
        top10 = country_counts.head(10)
        rest = len(ranked_df) - top10["count"].sum()
        pie_labels = list(top10["country_name"]) + ["Rest of World"]
        pie_values = list(top10["count"]) + [rest]

        fig3, ax3 = plt.subplots(figsize=(8, 5))
        ax3.pie(
            pie_values,
            labels=None,
            autopct=lambda pct: f"{pct:.1f}%" if pct > 2 else "",
            startangle=140,
            colors=plt.cm.tab20.colors[:len(pie_labels)]
        )
        ax3.set_title("Top 10 Countries' Share of Selected Airport Types", fontsize=12)
        ax3.legend(pie_labels, loc="center left", bbox_to_anchor=(1, 0.5), fontsize=8)
        plt.tight_layout()
        st.pyplot(fig3)
        plt.close(fig3)

        # Data table
        st.subheader("Full Rankings Table")
        st.dataframe(
            country_counts.rename(columns={"country_name": "Country", "count": "Airport Count"}),
            use_container_width=True,
            hide_index=True
        )