"""Property-based roundtrip tests for icalendar prop types."""
import datetime

import hypothesis.strategies as st
from hypothesis import example, given, settings

from icalendar.prop import vDate, vDatetime, vDuration, vText
from icalendar.prop.dt.utc_offset import vUTCOffset
from icalendar.prop.integer import vInt
from icalendar.prop.float import vFloat
from icalendar.prop.binary import vBinary
from icalendar.parser.string import _unescape_char

# --- strategies ---

# timedelta representable as a UTC offset: -23:59..+23:59, minute granularity
utc_offset_td = st.integers(min_value=-(23 * 60 + 59), max_value=23 * 60 + 59).map(
    lambda m: datetime.timedelta(minutes=m)
)

# timedelta representable by vDuration (days + seconds, no microseconds)
duration_td = st.builds(
    datetime.timedelta,
    days=st.integers(min_value=-9999, max_value=9999),
    seconds=st.integers(min_value=0, max_value=86399),
)

dates = st.dates(min_value=datetime.date(1900, 1, 1), max_value=datetime.date(9999, 12, 31))

datetimes_naive = st.datetimes(
    min_value=datetime.datetime(1900, 1, 1),
    max_value=datetime.datetime(9999, 12, 31, 23, 59, 59),
)

# vText: _escape_char converts \N (backslash+N) to a newline — lossy by design.
# Exclude that two-char sequence so the escape/unescape roundtrip is invertible.
safe_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",), blacklist_characters="\r"),
    max_size=200,
).filter(lambda s: "\\N" not in s)


# --- vUTCOffset roundtrip ---

@given(utc_offset_td)
@example(datetime.timedelta(0))
@example(datetime.timedelta(hours=5, minutes=30))
@example(datetime.timedelta(hours=-5))
@settings(max_examples=500)
def test_utcoffset_roundtrip(td):
    """vUTCOffset: from_ical(to_ical(td)) == td"""
    obj = vUTCOffset(td)
    assert vUTCOffset.from_ical(obj.to_ical()) == td


@given(utc_offset_td)
@settings(max_examples=200)
def test_utcoffset_to_ical_deterministic(td):
    """Same timedelta always serializes to the same string."""
    obj = vUTCOffset(td)
    assert obj.to_ical() == obj.to_ical()


# --- vDuration roundtrip ---

@given(duration_td)
@example(datetime.timedelta(0))
@example(datetime.timedelta(days=1))
@example(datetime.timedelta(seconds=3661))
@example(datetime.timedelta(days=-7))
@settings(max_examples=500)
def test_duration_roundtrip(td):
    """vDuration: from_ical(to_ical(td)) == td"""
    obj = vDuration(td)
    assert vDuration.from_ical(obj.to_ical().decode()) == td


# --- vDate roundtrip ---

@given(dates)
@example(datetime.date(1900, 1, 1))
@example(datetime.date(2000, 2, 29))
@settings(max_examples=500)
def test_date_roundtrip(d):
    """vDate: from_ical(to_ical(d)) == d"""
    obj = vDate(d)
    assert vDate.from_ical(obj.to_ical()) == d


# --- vDatetime roundtrip (naive) ---

@given(datetimes_naive)
@example(datetime.datetime(1900, 1, 1, 0, 0, 0))
@example(datetime.datetime(2000, 2, 29, 12, 30, 0))
@settings(max_examples=500)
def test_datetime_naive_roundtrip(dt):
    """vDatetime (naive): from_ical(to_ical(dt)) == dt (second precision)."""
    obj = vDatetime(dt)
    result = vDatetime.from_ical(obj.to_ical())
    # to_ical drops microseconds; compare at second precision
    assert result == dt.replace(microsecond=0)


# --- vInt roundtrip ---

@given(st.integers(min_value=-(2**31), max_value=2**31 - 1))
@example(0)
@example(-1)
@settings(max_examples=300)
def test_vint_roundtrip(n):
    """vInt: from_ical(to_ical(n)) == n"""
    obj = vInt(n)
    assert vInt.from_ical(obj.to_ical()) == n


# --- vFloat roundtrip ---

@given(st.floats(allow_nan=False, allow_infinity=False, min_value=-1e15, max_value=1e15))
@example(0.0)
@example(-1.5)
@settings(max_examples=300)
def test_vfloat_roundtrip(f):
    """vFloat: from_ical(to_ical(f)) == f"""
    obj = vFloat(f)
    assert float(vFloat.from_ical(obj.to_ical())) == f


# --- vBinary roundtrip ---
# vBinary stores data as a UTF-8 string internally (via to_unicode).
# The roundtrip is: str -> base64 -> decoded bytes -> back to str via utf-8.

@given(st.text(max_size=200))
@example("")
@example("hello world")
@settings(max_examples=300)
def test_vbinary_roundtrip(s):
    """vBinary: from_ical(to_ical(s)).decode() == s"""
    obj = vBinary(s)
    assert vBinary.from_ical(obj.to_ical()).decode("utf-8") == s


# --- vText escape/unescape ---
# vText.from_ical is a passthrough (no unescaping); it is used when reading
# an already-unescaped value from a parsed stream.
# The correct roundtrip is: _unescape_char(to_ical(s).decode()) == s

@given(safe_text)
@example("")
@example("hello, world")
@example("back\\slash")
@example("semi;colon")
@settings(max_examples=500)
def test_vtext_escape_roundtrip(s):
    """_unescape_char(vText(s).to_ical().decode()) == s"""
    obj = vText(s)
    assert _unescape_char(obj.to_ical().decode("utf-8")) == s
