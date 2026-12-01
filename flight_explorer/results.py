"""Accessible ranked-results markup, separate from airline/time formatting."""
from html import escape
import math

from .presentation import AIRLINES, format_departure_window


def render_results_table(ranked):
    """A real HTML table allows linked names and progressively sized top rows."""
    headings = ["Rank", "Airline", "Departure window", "Delay chance", "Historical delay cause", "Cancellation rate", "Completed samples"]
    rows = []
    for rank, (_, row) in enumerate(ranked.head(10).iterrows(), start=1):
        code = row["Reporting_Airline"]
        airline = AIRLINES.get(code)
        name = escape(airline.name if airline else str(code))
        if airline:
            title = escape(airline.note or "Search availability on the official airline website", quote=True)
            name = f'<a href="{escape(airline.website, quote=True)}" target="_blank" rel="noopener noreferrer" title="{title}">{name}</a>'
        name = f'<span class="mobile-rank">#{rank}</span>{name}'
        cause = escape(str(row.get("historical_cause", "Insufficient cause data")))
        samples = int(row.get("cause_samples", 0))
        share = row.get("cause_share", float("nan"))
        if share is not None and math.isfinite(float(share)):
            cause += f'<small>{share:.0%} of reported delay minutes</small>'
        cause += f'<small>{samples:,} flights with cause reports</small>'
        cells = [str(rank), name, escape(format_departure_window(row["DepTimeBlk"])),
                 f'{row["delay_probability"]:.1%}', cause, f'{row["cancellation_rate"]:.1%}',
                 f'{int(row["completed_samples"]):,}<small>{int(row["historical_flights"]):,} total historical flights</small>']
        classes = ["rank-cell", "airline-cell", "window-cell", "probability-cell", "cause-cell", "", ""]
        body = ''.join(f'<td class="{kind}" data-label="{heading}">{value}</td>' for heading, value, kind in zip(headings, cells, classes))
        rows.append(f'<tr class="result-row rank-{rank if rank <= 3 else "standard"}">{body}</tr>')
    header = ''.join(f'<th scope="col">{heading}</th>' for heading in headings)
    return '<table class="flight-results" aria-label="Top ten historical flight options"><thead><tr>' + header + '</tr></thead><tbody>' + ''.join(rows) + '</tbody></table>'
