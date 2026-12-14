"""Small optional Streamlit cache compatibility helpers.
"""

try:
    import streamlit as _streamlit
except ImportError:  # pragma: no cover - exercised in minimal test installs
    _streamlit = None


def cache_data(**kwargs):
    """Apply Streamlit data caching when available; otherwise be a no-op."""
    if _streamlit is None:
        return lambda function: function
    return _streamlit.cache_data(**kwargs)


def clear_data_cache():
    """Invalidate shared Streamlit data caches after database writes."""
    if _streamlit is not None:
        _streamlit.cache_data.clear()
