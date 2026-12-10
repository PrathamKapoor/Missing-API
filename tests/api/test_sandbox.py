from datetime import time, timedelta

import pytest

from missingapi.sandbox import DEMO_AS_OF, PartnerRequest, lookup

RECORDS = {
    "a": {"status": "waitlisted", "departs": "16:40"},
    "b": {"status": "confirmed", "departs": "16:40"},
    "c": {"status": "cancelled", "departs": "16:40"},
}


@pytest.mark.parametrize(("ref", "purpose", "delay", "expected"), [
    ("a", "rebooking", 0, "unconfirmed"),
    ("c", "rebooking", 0, "unconfirmed"),
    ("b", "marketing", 0, "unknown"),
    ("b", "rebooking", 301, "unknown"),
    ("b", "rebooking", 300, "confirmed"),
])
def test_partner_lookup_semantics(ref, purpose, delay, expected):
    request = PartnerRequest(passenger_ref=ref, purpose=purpose, coverage_deadline=time(18),
                             as_of=DEMO_AS_OF + timedelta(seconds=delay))
    response = lookup(RECORDS, request, "r1", DEMO_AS_OF)
    assert response.status == expected
    assert response.source_revision == "r1"
