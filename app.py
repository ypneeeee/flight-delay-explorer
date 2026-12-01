"""Run from the repository root: streamlit run app.py."""
import os
import base64
from datetime import date
from html import escape
from pathlib import Path

import streamlit as st

from flight_explorer.model import DEFAULT_ARTIFACT, load_artifact, rank_options
from flight_explorer.presentation import AIRLINES, airline_label, format_departure_window
from flight_explorer.results import render_results_table

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Flight Delay Explorer", layout="wide")
css = (ROOT / "styles" / "tokens.css").read_text() + (ROOT / "styles" / "app.css").read_text()
sunset = base64.b64encode((ROOT / "sunsetview.png").read_bytes()).decode("ascii")
css += f':root {{ --sunset-image: url("data:image/png;base64,{sunset}"); }}'
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
flight_stage = st.container(key="flight_stage")
flight_stage.markdown(
    '<header class="app-masthead"><h1>Flight Delay Explorer</h1>'
    '<p>Compare historical airline and departure-window options before you book.</p></header>',
    unsafe_allow_html=True,
)


def route_board(origin, destination, chosen_date, window, ranked=None):
    """Present the actual selected route and scored values, without sample data."""
    route = f'{escape(origin)} <span aria-hidden="true">/</span> {escape(destination)}'
    details = (
        '<dl class="route-details">'
        f'<div><dt>Travel date</dt><dd>{chosen_date:%a, %b %d, %Y}</dd></div>'
        f'<div><dt>Departure window</dt><dd>{escape(format_departure_window(window))}</dd></div></dl>'
    )
    result = ''
    if ranked is not None and not ranked.empty:
        best = ranked.iloc[0]
        result = (
            '<div class="leading-option">'
            '<div class="leading-probability">'
            f'<strong>{best["delay_probability"]:.1%}</strong>'
            '<p>Lowest estimated delay chance</p></div>'
            '<dl class="leading-details">'
            f'<div><dt>Airline</dt><dd>{escape(airline_label(best["Reporting_Airline"]))}</dd></div>'
            f'<div><dt>Departure window</dt><dd>{escape(format_departure_window(best["DepTimeBlk"]))}</dd></div>'
            '</dl></div>'
        )
    st.markdown(
        f'<section class="route-board" aria-label="Selected route">'
        f'<h2 aria-label="{escape(origin)} to {escape(destination)}">{route}</h2>'
        f'{details}{result}</section>', unsafe_allow_html=True,
    )


@st.cache_resource
def cached_artifact(path, modified):
    return load_artifact(path)


def main():
    path = Path(os.environ.get("FLIGHT_MODEL_PATH", str(DEFAULT_ARTIFACT)))
    try:
        with st.spinner("Loading flight history…"):
            artifact = cached_artifact(str(path), path.stat().st_mtime_ns)
    except FileNotFoundError:
        st.info("Flight history is not ready. Build the model bundle to start comparing routes.")
        st.code("python -m flight_explorer.train\nstreamlit run app.py", language="bash")
        return
    except Exception:
        st.error("The model bundle could not be loaded. Rebuild it using the installed dependencies.")
        return
    lookup, meta = artifact["lookup"], artifact["metadata"]
    if lookup.empty:
        st.warning("No routes are available. Rebuild the bundle with a wider data range.")
        return

    def initial(key, values, default):
        value = st.query_params.get(key, default)
        return values.index(value) if value in values else 0

    origins = sorted(lookup["Origin"].unique())
    airports = sorted(set(origins) | set(lookup["Dest"]))
    windows = ["Any time"] + sorted(lookup["DepTimeBlk"].unique())
    try:
        travel_date = date.fromisoformat(st.query_params.get("date", date.today().isoformat()))
    except ValueError:
        travel_date = date.today()
    travel_date = min(max(travel_date, date(2000, 1, 1)), date(2100, 12, 31))
    search, comparison = flight_stage.columns([1, 2], gap="large")
    with search:
        with st.form("route_search"):
            origin = st.selectbox("Origin airport", origins, index=initial("origin", origins, "LAX"))
            destination = st.selectbox("Destination airport", airports, index=initial("destination", airports, "JFK"))
            chosen_date = st.date_input("Travel date", value=travel_date, min_value=date(2000, 1, 1), max_value=date(2100, 12, 31))
            window = st.selectbox("Preferred departure window", windows, index=initial("window", windows, "Any time"),
                                  format_func=format_departure_window,
                                  help="Departure times are local to the origin airport.")
            submitted = st.form_submit_button("Compare options", type="primary", use_container_width=True)
        st.caption(f"History: {meta['history_start']} to {meta['history_end']}. Times are origin-local.")
    if submitted:
        st.query_params.from_dict({"origin": origin, "destination": destination,
                                   "date": chosen_date.isoformat(), "window": window})
    if not submitted and "origin" not in st.query_params:
        with comparison:
            route_board(origin, destination, chosen_date, window)
            st.markdown(
                '<div class="comparison-empty"><h3>Compare options</h3>'
                '<p>Choose your route, date and departure window, then compare options.</p></div>',
                unsafe_allow_html=True,
            )
        return
    if origin == destination:
        with comparison:
            route_board(origin, destination, chosen_date, window)
            st.warning("Choose different origin and destination airports.")
        return
    try:
        with st.spinner("Comparing historical options…"):
            ranked = rank_options(artifact, origin, destination, chosen_date, window)
    except ValueError as error:
        with comparison:
            route_board(origin, destination, chosen_date, window)
            st.warning(str(error))
        return
    if ranked.empty:
        with comparison:
            route_board(origin, destination, chosen_date, window)
            st.warning(f"Insufficient data for this route or window. Each option needs at least "
                       f"{meta['min_samples']} completed flights. Try another window or route.")
        return
    with comparison:
        route_board(origin, destination, chosen_date, window, ranked)
    st.subheader(f"{origin} to {destination}")
    st.caption(f"For {chosen_date:%B %d, %Y}. Lowest estimated delay chance first.")
    top_results = ranked.head(10).copy()
    st.caption("Showing up to 10 historical options, ranked by estimated delay chance. Airline names open official booking or partner guidance; availability is not confirmed here.")
    st.markdown(render_results_table(top_results), unsafe_allow_html=True)
    export = top_results.copy()
    export["Airline"] = export["Reporting_Airline"].map(lambda code: AIRLINES[code].name if code in AIRLINES else code)
    export["Departure window"] = export["DepTimeBlk"].map(format_departure_window)
    export = export.drop(columns=["Reporting_Airline", "DepTimeBlk", "FlightDate", "Distance"], errors="ignore")
    st.download_button("Download top 10 results", export.to_csv(index=False), file_name="flight-options.csv", mime="text/csv")
    for code in dict.fromkeys(ranked.head(3)["Reporting_Airline"]):
        airline = AIRLINES.get(code)
        if airline and airline.note:
            st.caption(airline.note)
        if code == "YX":
            st.markdown("Search Republic's partners: [American](https://www.aa.com/), [Delta](https://www.delta.com/), [United](https://www.united.com/).")
    st.caption("Delay means arriving at least 15 minutes late, conditional on a completed, "
               "non-diverted flight. Historical options are not a live flight schedule.")
    st.caption("Historical causes describe past delayed flights, not the reason a future flight will be late. Shares refer to reported delay minutes, not the percentage of flights.")
    with st.expander("How to read these estimates"):
        st.write("Cause summaries pool the same route, airline and departure window across the historical period. "
                 "They use completed, non-diverted flights arriving at least 15 minutes late, with complete nonnegative cause reports and positive reported minutes. "
                 "At least 30 reported flights are required. Missing reports and all-zero reports are not treated as evidence of no delay cause. "
                 "The leading cause's share uses total minutes across all five reported causes as its denominator. "
                 "The aviation-system category can include non-extreme weather. These summaries are not inputs to the prediction model.")
        st.markdown("[BTS delay-cause definitions](https://www.bts.gov/topics/airlines-and-airports/understanding-reporting-causes-flight-delays-and-cancellations)")
        st.write("The date supplies month and weekday, not live weather or a timetable. "
                 "Sample sizes cover the entire historical period for each route, airline "
                 "and window, not only the selected month or weekday. Cancellation rates "
                 "use all historical flights as their denominator, including cancellations.")
        st.write(f"The model was fitted on {meta['training_rows']:,} flights. "
                 "The regression model uses airline, origin, departure window, "
                 "month, weekday and distance. Destination selects route options "
                 "and distance; it has no separate coefficient. Estimated rankings "
                 "are historical comparisons, not guarantees.")


main()
