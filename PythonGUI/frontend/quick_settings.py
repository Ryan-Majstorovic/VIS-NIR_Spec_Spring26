"""Pin existing setting controls to the operator workspace."""

from collections.abc import Callable, Iterable

from kivy.metrics import dp, sp
from kivy.uix.behaviors import FocusBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from frontend.choice_widgets import ACCENT_COLOR, ACTIVATE_KEYS, TEXT_COLOR


class PinCheckBox(FocusBehavior, CheckBox):
    def keyboard_on_key_down(self, window, keycode, text, modifiers):
        if keycode[1] in ACTIVATE_KEYS and not modifiers:
            self.active = not self.active
            return True
        return super().keyboard_on_key_down(window, keycode, text, modifiers)


class QuickSettings:
    def __init__(
        self, contents: BoxLayout, pins: Iterable[str], save: Callable[[list[str]], bool],
        on_visibility_change: Callable[[], None],
    ) -> None:
        self.contents = contents
        self.pins = list(dict.fromkeys(pins))
        self._save = save
        self._on_visibility_change = on_visibility_change
        self.controls: dict[str, tuple[PinCheckBox, Widget]] = {}
        self._restoring = False

    @property
    def has_shortcuts(self) -> bool:
        return bool(self.contents.children)

    def pin_option(self, key: str, main: Widget, shortcut: Widget, *, width: float) -> BoxLayout:
        check = PinCheckBox(active=key in self.pins, color=ACCENT_COLOR, size_hint_x=None, width=dp(32))
        check.bind(active=lambda _, active: self._set_pinned(key, active))
        self.controls[key] = (check, shortcut)

        caption = Label(text="Show in Quick Settings", color=TEXT_COLOR, font_size=sp(12),
                        halign="left", valign="middle")
        caption.bind(size=caption.setter("text_size"))
        pin = BoxLayout(size_hint=(None, None), width=dp(164), height=dp(32))
        pin.add_widget(check)
        pin.add_widget(caption)

        row = BoxLayout(size_hint_y=None, spacing=dp(6))
        main.size_hint_x = None
        main.pos_hint = {"center_y": 0.5}
        pin.pos_hint = {"center_y": 0.5}
        row.add_widget(main)
        row.add_widget(pin)

        def layout(*_args):
            stacked = row.width < dp(360)
            row.orientation = "vertical" if stacked else "horizontal"
            if stacked:
                main.width = row.width
                row.height = main.height + pin.height + row.spacing
            else:
                main.width = min(width, row.width - pin.width - row.spacing)
                row.height = max(main.height, pin.height)

        row.bind(width=layout)
        main.bind(height=layout)
        layout()
        return row

    def _set_pinned(self, key: str, active: bool) -> None:
        if self._restoring or active == (key in self.pins):
            return
        pins = self.pins + [key] if active else [pin for pin in self.pins if pin != key]
        if self._save(pins):
            was_visible = self.has_shortcuts
            self.pins = pins
            self.refresh()
            if self.has_shortcuts != was_visible:
                self._on_visibility_change()
        else:
            self._restoring = True
            try:
                self.controls[key][0].active = not active
            finally:
                self._restoring = False

    def refresh(self) -> None:
        self.contents.clear_widgets()
        for key in self.pins:
            if key in self.controls:
                self.contents.add_widget(self.controls[key][1])
