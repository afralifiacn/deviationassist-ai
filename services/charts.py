"""Shared chart style for DeviationAssist AI: minimalist flat bar charts.

Style: solid L-shaped axes (left + bottom), no gridlines or ticks, sharp-cornered
bars of equal width, one navy-to-teal vertical gradient for every bar (a single
series, so one hue), the count printed on each bar's cap, hover tooltip.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

import altair as alt
import pandas as pd

_AXIS_INK = "#1F2D3D"  # theme text colour, used for the L-shaped axis lines
_LABEL_INK = "#4A5A68"  # category labels (text token, never the bar colour)
_VALUE_INK = "#1F2D3D"  # count on each bar
_FONT = "Inter, sans-serif"

# Bottom (dark navy-teal) to top (brand teal). Both ends clear 3:1 against the
# off-white page, so every part of a bar stays visible.
BAR_GRADIENT = alt.Gradient(
    gradient="linear",
    x1=0, x2=0, y1=1, y2=0,  # bottom -> top
    stops=[
        alt.GradientStop(color="#0F3B52", offset=0),
        alt.GradientStop(color="#1E93A8", offset=1),
    ],
)

BAR_WIDTH = 24  # px, capped so bars never fill their slot


def count_bar_chart(
    counts: Mapping[str, int],
    *,
    category_title: str,
    order: Iterable[str] | None = None,
    height: int = 260,
) -> alt.LayerChart:
    """Vertical bar chart of counts per category.

    ``order`` fixes the bar order (e.g. the workflow order of statuses); categories
    missing from ``counts`` are drawn as zero. Without it, bars go from most to fewest.
    """
    if order is not None:
        names = list(order)
        names += [name for name in counts if name not in names]
    else:
        names = sorted(counts, key=lambda name: (-counts[name], name))
    data = pd.DataFrame({"category": names, "count": [int(counts.get(n, 0)) for n in names]})
    top = max(int(data["count"].max()) if len(data) else 0, 1)

    base = alt.Chart(data).encode(
        x=alt.X(
            "category:N",
            sort=names,
            title=None,
            axis=alt.Axis(
                domain=True,
                domainColor=_AXIS_INK,
                domainWidth=2,
                ticks=False,
                grid=False,
                labelAngle=0,
                labelColor=_LABEL_INK,
                labelFont=_FONT,
                labelFontSize=12,
                labelPadding=10,
                labelExpr="split(datum.label, ' ')",  # wrap long names onto lines
                # Fixed label band, so charts side by side share one baseline
                # whether or not their labels wrap.
                minExtent=44,
                maxExtent=44,
            ),
            scale=alt.Scale(paddingInner=0.45, paddingOuter=0.35),
        ),
        y=alt.Y(
            "count:Q",
            title=None,
            axis=alt.Axis(
                domain=True,
                domainColor=_AXIS_INK,
                domainWidth=2,
                ticks=False,
                grid=False,
                labels=False,
            ),
            # Headroom so the count above the tallest bar is not clipped.
            scale=alt.Scale(domain=[0, top * 1.22], nice=False),
        ),
    )

    bars = base.mark_bar(
        size=BAR_WIDTH, color=BAR_GRADIENT, cornerRadius=0
    ).encode(
        tooltip=[
            alt.Tooltip("category:N", title=category_title),
            alt.Tooltip("count:Q", title="Deviations"),
        ]
    )
    values = base.mark_text(
        dy=-9, color=_VALUE_INK, font=_FONT, fontSize=13, fontWeight=600
    ).encode(text="count:Q")

    return (
        alt.layer(bars, values)
        .properties(height=height)
        # One configure call: a second .configure() would replace the view settings.
        .configure(background="transparent", view=alt.ViewConfig(stroke=None))
    )
