"""Fixed (touch-safe) Plotly charts for 71wm.

On phones a touch used to start a zoom box and the chart 'emptied'. Charts are fixed (no zoom, no pan);
tapping still shows the values.

This lives in its own module on purpose. app.py runs again on every visit, click and auto-refresh; a wrapper
defined inside app.py and set on the shared streamlit module kept a reference to that run's whole page
(the forecast table, the raw model data) and wrapped the previous run's wrapper, so memory grew with every rerun
until Render restarted the service. Python imports this module once per server process, so install() wraps
st.plotly_chart exactly once and keeps nothing from any page run.
"""
from typing import Any

_MARK = "_71wm_touch_safe"


def install(st: Any) -> None:
    current = st.plotly_chart
    if getattr(current, _MARK, False):
        return
    original = current

    def touch_safe_chart(fig, *args, **kwargs):
        try:
            fig.update_layout(dragmode=False)
            fig.update_xaxes(fixedrange=True)
            fig.update_yaxes(fixedrange=True)
        except Exception:
            pass
        cfg = dict(kwargs.pop("config", None) or {})
        cfg.update({"scrollZoom": False, "doubleClick": False, "showTips": False})
        cfg.setdefault("displayModeBar", False)
        kwargs["config"] = cfg
        return original(fig, *args, **kwargs)

    setattr(touch_safe_chart, _MARK, True)
    touch_safe_chart.__doc__ = original.__doc__
    st.plotly_chart = touch_safe_chart
