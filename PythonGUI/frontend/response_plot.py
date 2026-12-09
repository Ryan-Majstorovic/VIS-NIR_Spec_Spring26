"""Full-range preview of the selected wavelength and response columns."""
from functools import lru_cache
from math import ceil, floor, log10

from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.widget import Widget


@lru_cache(maxsize=160)
def _caption(text, size):
    label = CoreLabel(text=text, font_size=size, color=(.15, .22, .25, 1))
    label.refresh()
    return label.texture


def _ticks(low, high, intervals):
    rough = (high - low) / intervals
    decade = 10 ** floor(log10(rough))
    step = next(n * decade for n in (1, 2, 2.5, 5, 10) if n * decade >= rough)
    return [i * step for i in range(ceil(low / step), floor(high / step) + 1)]


class ResponsePlot(Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint_y=None, height=0, **kwargs)
        self.component = None
        self.redraw = Clock.create_trigger(self._draw, -1)
        self.bind(size=self.redraw, pos=self.redraw)

    def set_curve(self, component):
        self.component = component
        self.height = dp(218) if component is not None else 0
        self.redraw()

    def _draw(self, *_):
        self.canvas.clear()
        if self.component is None or self.width < dp(140):
            return
        component = self.component
        points = component.points
        lo, hi = points[0][0], points[-1][0]
        factor = 100 if component.scale == "Percent" else 1
        top_value = max(1, max(value for _, value in points)) * factor
        left, right = self.x + dp(48), self.right - dp(25)
        bottom, top = self.y + dp(45), self.top - dp(26)

        def caption(text, x, y, align=.5):
            texture = _caption(text, sp(12))
            Color(1, 1, 1, 1)
            Rectangle(texture=texture, pos=(x - texture.width * align, y - texture.height / 2),
                      size=texture.size)

        with self.canvas:
            Color(1, 1, .99, 1)
            Rectangle(pos=self.pos, size=self.size)
            title = {"Percent": "Efficiency (%)", "Fraction": "Efficiency (fraction)",
                     "Relative": "Relative response"}[component.scale]
            caption(title, left, self.top - dp(12), 0)
            caption("Wavelength (nm)", (left + right) / 2, self.y + dp(10))
            for value in _ticks(lo, hi, max(2, int((right - left) / dp(77)))):
                x = left + (value - lo) / (hi - lo) * (right - left)
                Color(.85, .87, .86, 1)
                Line(points=(x, bottom, x, top))
                caption(f"{value:g}", x, bottom - dp(12))
            for value in _ticks(0, top_value, 4):
                y = bottom + (value / top_value) * (top - bottom)
                Color(.85, .87, .86, 1)
                Line(points=(left, y, right, y))
                caption(f"{value:g}", left - dp(6), y, 1)
            Color(.30, .36, .36, 1)
            Line(points=(left, top, left, bottom, right, bottom))
            Color(.04, .40, .42, 1)
            # Overlap consecutive strips at one sample for large vendor tables.
            for start in range(0, len(points) - 1, 2048):
                coords = []
                for wavelength, response in points[start:start + 2049]:
                    coords.extend((left + (wavelength - lo) / (hi - lo) * (right - left),
                                   bottom + (response * factor / top_value) * (top - bottom)))
                Line(points=coords, width=dp(1.4), joint="bevel")
