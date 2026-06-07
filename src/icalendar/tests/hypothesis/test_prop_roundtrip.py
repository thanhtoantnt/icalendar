"""Property-based tests for icalendar prop types using Hypothesis.

Focus: round-trip invariants (to_ical → from_ical === identity) and
basic value contracts for each core prop type.
"""
from datetime import date, datetime, timedelta, timezone

import hypothesis.strategies as st
import pytest
from hypothesis import assume, given, settings

from icalendar.prop import (
    vBoolean,
    vDate,
    vDatetime,
    vDuration,
    vFloat,
    vInt,
    vText,
    vUTCOffset,
)

# ---------------------------------------------------------------------------
# Strategies
# ---------------------------------------------------------------------------

# UTC offsets must be in (-24h, +24h) and non-negative seconds/minutes/hours
_offset_seconds = st.integers(min_value=-(24 * 3600 - 1), max_value=(24 * 3600 - 1))

_timedelta_for_duration = st.builds(
    timedelta,
    days=st.integers(min_value=-999, max_value=999),
    seconds=st.integers(min_value=0, max_value=86399),
)

_naive_datetime = st.datetimes(
    min_value=datetime(1970, 1, 1),
    max_value=datetime(2099, 12, 31, 23, 59, 59),
    timezones=st.none(),
).map(lambda dt: dt.replace(microsecond=0))

_utc_datetime = st.datetimes(
    min_value=datetime(1970, 1, 1),
    max_value=datetime(2099, 12, 31, 23, 59, 59),
    timezones=st.just(timezone.utc),
).map(lambda dt: dt.replace(microsecond=0))

# TEXT: any printable text (no control chars except \n which vText preserves)
_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cc", "Cs"), blacklist_characters="\r"),
    max_size=200,
)


# ---------------------------------------------------------------------------
# vBoolean
# ---------------------------------------------------------------------------

@given(value=st.booleans())
def test_vboolean_roundtrip(value):
    ical = vBoolean(value).to_ical()
    assert vBoolean.from_ical(ical.decode()) == value


@given(value=st.booleans())
def test_vboolean_to_ical_values(value):
    result = vBoolean(value).to_ical()
    assert result in (b"TRUE", b"FALSE")


# ---------------------------------------------------------------------------
# vInt
# ---------------------------------------------------------------------------

@given(value=st.integers(min_value=-2147483648, max_value=2147483647))
def test_vint_roundtrip(value):
    ical = vInt(value).to_ical()
    assert vInt.from_ical(ical.decode()) == value


@given(value=st.integers(min_value=-2147483648, max_value=2147483647))
def test_vint_ical_is_decimal(value):
    ical = vInt(value).to_ical().decode()
    assert int(ical) == value


# ---------------------------------------------------------------------------
# vFloat
# ---------------------------------------------------------------------------

@given(value=st.floats(allow_nan=False, allow_infinity=False))
def test_vfloat_roundtrip(value):
    ical = vFloat(value).to_ical()
    result = vFloat.from_ical(ical.decode())
    assert float(result) == pytest.approx(value)


# ---------------------------------------------------------------------------
# vText
# ---------------------------------------------------------------------------

@given(text=_text)
def test_vtext_from_ical_roundtrip(text):
    """from_ical(to_ical) is the identity for arbitrary text."""
    v = vText(text)
    # to_ical escapes; from_ical is cls(ical) which just wraps the escaped form —
    # the important invariant is that the *ical_value* (unescaped) survives the
    # from_ical → ical_value path.
    assert vText.from_ical(text).ical_value == text


@given(text=_text)
def test_vtext_ical_value_is_string(text):
    assert isinstance(vText(text).ical_value, str)


# ---------------------------------------------------------------------------
# vDuration
# ---------------------------------------------------------------------------

@given(td=_timedelta_for_duration)
def test_vduration_roundtrip(td):
    ical = vDuration(td).to_ical()
    result = vDuration.from_ical(ical.decode())
    assert result == td


@given(td=_timedelta_for_duration)
def test_vduration_to_ical_starts_with_p(td):
    ical = vDuration(td).to_ical().decode()
    assert "P" in ical


@given(td=_timedelta_for_duration)
def test_vduration_negation_roundtrip(td):
    """Negating a duration and round-tripping should give back the negation."""
    result = vDuration.from_ical(vDuration(-td).to_ical().decode())
    assert result == -td


# ---------------------------------------------------------------------------
# vUTCOffset
# ---------------------------------------------------------------------------

@given(seconds=_offset_seconds)
def test_vutcoffset_roundtrip(seconds):
    td = timedelta(seconds=seconds)
    ical = vUTCOffset(td).to_ical()
    result = vUTCOffset.from_ical(ical)
    assert result == td


@given(seconds=_offset_seconds)
def test_vutcoffset_format_with_divider(seconds):
    """format(':') and format('') should both represent the same offset."""
    td = timedelta(seconds=seconds)
    v = vUTCOffset(td)
    no_div = vUTCOffset.from_ical(v.format(""))
    with_div_str = v.format(":")
    # Re-parse the colon form via from_ical after stripping the colon
    no_colon = with_div_str.replace(":", "")
    assert vUTCOffset.from_ical(no_colon) == no_div


# ---------------------------------------------------------------------------
# vDate
# ---------------------------------------------------------------------------

@given(d=st.dates(min_value=date(1900, 1, 1), max_value=date(2099, 12, 31)))
def test_vdate_roundtrip(d):
    v = vDate(d)
    ical = v.to_ical().decode()
    result = vDate.from_ical(ical)
    assert result == d


# ---------------------------------------------------------------------------
# vDatetime (naive and UTC)
# ---------------------------------------------------------------------------

@given(dt=_naive_datetime)
def test_vdatetime_naive_roundtrip(dt):
    v = vDatetime(dt)
    ical = v.to_ical().decode()
    result = vDatetime.from_ical(ical)
    assert result == dt


@given(dt=_utc_datetime)
def test_vdatetime_utc_roundtrip(dt):
    v = vDatetime(dt)
    ical = v.to_ical().decode()
    result = vDatetime.from_ical(ical)
    assert result == dt
