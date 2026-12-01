"""Display-only airline links and time labels; raw model features stay intact.

Official booking endpoints checked November 30, 2026. Regional guidance:
https://skywest.com/fly-skywest-airlines
https://rjet.com/passengers/customer-service-plan/
https://www.aa.com/web/i18n/customer-service/about-us/american-airlines-group.html
https://www.spiritrestructuring.com/guests
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Airline:
    name: str
    website: str
    note: str = ""


AIRLINES = {
    "WN": Airline("Southwest Airlines", "https://www.southwest.com/"),
    "B6": Airline("JetBlue", "https://www.jetblue.com/"),
    "MQ": Airline("Envoy Air", "https://www.aa.com/", "Envoy (MQ) flights are sold through American Airlines."),
    "UA": Airline("United Airlines", "https://www.united.com/"),
    "OO": Airline("SkyWest Airlines", "https://skywest.com/fly-skywest-airlines", "SkyWest (OO): choose the relevant partner on its reservations page; this dataset does not identify the ticketing airline."),
    "F9": Airline("Frontier Airlines", "https://www.flyfrontier.com/"),
    "G4": Airline("Allegiant Air", "https://www.allegiantair.com/"),
    "OH": Airline("PSA Airlines", "https://www.aa.com/", "PSA (OH) flights are sold through American Airlines."),
    "AA": Airline("American Airlines", "https://www.aa.com/"),
    "YX": Airline("Republic Airways", "https://rjet.com/passengers/customer-service-plan/", "Republic (YX) operates for American, Delta and United. Search those partners; this dataset does not identify the ticketing airline."),
    "DL": Airline("Delta Air Lines", "https://www.delta.com/"),
    "HA": Airline("Hawaiian Airlines", "https://www.hawaiianairlines.com/search/"),
    "NK": Airline("Spirit Airlines", "https://www.spiritrestructuring.com/guests", "Spirit (NK): its official site reports no flights available for purchase. The link opens carrier status, not booking."),
    "AS": Airline("Alaska Airlines", "https://www.alaskaair.com/"),
}


def airline_label(code):
    airline = AIRLINES.get(code)
    return airline.name if airline else str(code)


def format_departure_window(window):
    """Convert BTS clock blocks only for presentation, including midnight/noon."""
    value = str(window)
    if len(value) != 9 or value[4] != "-":
        return value

    def clock(hhmm):
        if not hhmm.isdigit():
            raise ValueError
        hour, minute = int(hhmm[:2]), int(hhmm[2:])
        if not (0 <= hour < 24 and 0 <= minute < 60):
            raise ValueError
        return f"{hour % 12 or 12}:{minute:02d} {'AM' if hour < 12 else 'PM'}"

    try:
        return f"{clock(value[:4])} to {clock(value[5:])}"
    except ValueError:
        return value


def top_booking_links(codes):
    """Only the first three ranked rows receive links; unknown codes stay blank."""
    return [AIRLINES[code].website if i < 3 and code in AIRLINES else None
            for i, code in enumerate(codes)]
