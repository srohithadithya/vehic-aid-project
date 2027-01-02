"""
City/state extraction for region-based reporting.

Bookings store a readable address (Google's formatted_address, e.g.
"12 MG Road, Bengaluru, Karnataka 560001, India"). The state is found by
matching a known Indian state or union territory, and the city is the part
just before it. No network call is made, so this is safe inside save().
"""
import re

# Canonical names, plus spellings seen in addresses mapped to them.
STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh", "Goa",
    "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka", "Kerala",
    "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram", "Nagaland",
    "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu", "Telangana", "Tripura",
    "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
    "Ladakh", "Lakshadweep", "Puducherry",
]
_ALIASES = {
    "orissa": "Odisha",
    "pondicherry": "Puducherry",
    "new delhi": "Delhi",
    "nct of delhi": "Delhi",
    "national capital territory of delhi": "Delhi",
    "uttaranchal": "Uttarakhand",
    "jammu & kashmir": "Jammu and Kashmir",
    "andaman & nicobar islands": "Andaman and Nicobar Islands",
}
_LOOKUP = {name.lower(): name for name in STATES} | _ALIASES

_PIN = re.compile(r"\b\d{6}\b")


def normalize_state(value):
    """Return the canonical state name for user input, or "" if it is not a known state."""
    return _LOOKUP.get((value or "").strip().lower(), "")


def region_from_address(address):
    """Return (city, state) parsed from an address; ("", "") when no state is recognised."""
    if not address:
        return "", ""
    parts = [_PIN.sub("", p).strip() for p in address.split(",")]
    parts = [p for p in parts if p and p.lower() != "india"]
    # Walk from the end: the state is usually the last or second-to-last part.
    for i in range(len(parts) - 1, -1, -1):
        state = normalize_state(parts[i])
        if state:
            city = parts[i - 1] if i > 0 else ""
            # "New Delhi, Delhi": the city part can itself be a state alias.
            if normalize_state(city) == state and state != "Delhi":
                city = ""
            return city[:100], state
    return "", ""
