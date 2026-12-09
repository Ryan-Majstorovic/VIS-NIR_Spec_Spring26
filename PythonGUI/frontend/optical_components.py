"""Kivy controls for the wavelength-dependent optical response editor."""
from pathlib import Path
import sys

import numpy as np
from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.filechooser import FileChooserListView
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleview.views import RecycleDataViewBehavior
from kivy.uix.textinput import TextInput
from pydantic import ValidationError

from backend.models.config import has_saved_wavelength_mapping
from backend.processing.calibration_manager import CalibrationManager, MIN_NORMALIZED_QE_RESPONSE
from backend.processing.optical_response import csv_rows, detect_layout, import_component, pixel_response
from backend.processing.wavelength_map import indices_to_wavelengths
from frontend.choice_widgets import AppSpinner, SettingSwitch, TEXT_COLOR
from frontend.response_plot import ResponsePlot
from frontend.windows_dialogs import choose_component_response_path

ROW = dp(34)
CREAM, STRIPE, SELECTED = (.97, .96, .92, 1), (.93, .92, .87, 1), (.80, .89, .83, 1)


def row():
    return BoxLayout(size_hint_y=None, height=ROW, spacing=dp(6))


def column():
    box = BoxLayout(orientation="vertical", size_hint_y=None, height=0, spacing=dp(4))
    box.bind(minimum_height=box.setter("height"))
    return box


def label(text, **kwargs):
    widget = Label(text=text, color=TEXT_COLOR, halign="left", valign="middle",
                   size_hint_y=None, height=ROW, **kwargs)
    widget.bind(size=lambda w, size: setattr(w, "text_size", size))
    return widget


def action(text, callback, *, primary=False):
    button = Button(text=text, size_hint_y=None, height=ROW, background_normal="",
                    background_color=(.20, .29, .31, 1) if primary else (.97, .96, .93, 1),
                    color=(1, 1, 1, 1) if primary else TEXT_COLOR)
    button.bind(on_release=lambda *_: callback())
    return button


def fixed(widget, width):
    widget.size_hint_x = None
    widget.width = dp(width)
    return widget


def surface(widget, rgba):
    with widget.canvas.before:
        Color(*rgba)
        rect = Rectangle(pos=widget.pos, size=widget.size)
    widget.bind(pos=lambda w, v: setattr(rect, "pos", v), size=lambda w, v: setattr(rect, "size", v))


def entry(text="", **kwargs):
    return TextInput(text=text, multiline=False, size_hint_y=None, height=ROW, **kwargs)


class PixelRow(RecycleDataViewBehavior, BoxLayout):
    def __init__(self, **kwargs):
        super().__init__(spacing=dp(6), **kwargs)
        with self.canvas.before:
            self.tint = Color(*CREAM)
            self.rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda w, v: setattr(self.rect, "pos", v), size=lambda w, v: setattr(self.rect, "size", v))
        self.cells = [label("", font_size="13sp", bold=i in (0, 3)) for i in range(4)]
        for widget in self.cells:
            self.add_widget(widget)

    def refresh_view_attrs(self, rv, index, data):
        self.tint.rgba = SELECTED if data["selected"] else STRIPE if index % 2 else CREAM
        for widget, value in zip(self.cells, data["values"]):
            widget.text = value
        return super().refresh_view_attrs(rv, index, {})


class ComponentImport(BoxLayout):
    def __init__(self, component, commit, cancel, remove=None, reference_nm=None, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(4), padding=dp(8), **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.commit = commit
        self.dismiss = cancel
        self.source = component.source if component else ""
        self._detect_new_csv = True
        body = self
        surface(self, CREAM)
        body.add_widget(label("Edit optical component" if component else "Add optical component", bold=True))
        self.name = entry(component.name if component else "", hint_text="Component name")
        body.add_widget(self.name)
        self.plot = ResponsePlot()
        body.add_widget(self.plot)
        self.probe = SettingSwitch(text="Probe (select one probe at a time)", active=bool(component and component.probe), height=ROW)
        body.add_widget(self.probe)
        self.file_button = action("Replace CSV file…" if component else "Choose CSV file…", self.browse)
        body.add_widget(self.file_button)
        self.raw = TextInput(multiline=True, size_hint_y=None, height=dp(115), hint_text="Or paste CSV data here")
        body.add_widget(self.raw)
        self.delimiter = AppSpinner(text="Comma", values=("Comma", "Semicolon", "Tab"))
        self.header = entry("1", input_filter="int")
        self.wave = AppSpinner(text="")
        self.response = AppSpinner(text="")
        self.unit = AppSpinner(text="nm", values=("nm", "µm"))
        self.scale = AppSpinner(text=component.scale if component else "Percent", values=("Percent", "Fraction", "Relative"))
        anchor = component.reference_nm if component else reference_nm or 550
        self.reference = entry(str(anchor) if anchor is not None else "", hint_text="Use calibration reference")
        self.reference_row = row()
        self.reference_row.add_widget(label("Relative response reference (nm)"))
        self.reference_row.add_widget(self.reference)
        for title, field in (("Delimiter", self.delimiter), ("Header line (0 for no header)", self.header),
                             ("Wavelength column", self.wave), ("Response column", self.response),
                             ("Wavelength unit", self.unit), ("Response scale", self.scale)):
            group = row()
            group.add_widget(label(title))
            group.add_widget(field)
            body.add_widget(group)
        self.status = label("")
        body.add_widget(self.status)
        def show_relative(*_):
            if self.scale.text == "Relative" and self.reference_row.parent is None:
                self.add_widget(self.reference_row, index=self.children.index(self.status)+1)
            elif self.scale.text != "Relative" and self.reference_row.parent:
                self.remove_widget(self.reference_row)
        self.scale.bind(text=show_relative)
        show_relative()
        self.gap_list = TextInput(readonly=True, size_hint_y=None, height=0, background_color=CREAM)
        body.add_widget(self.gap_list)
        buttons = row()
        if remove:
            buttons.add_widget(action("Remove component", remove))
        buttons.add_widget(action("Cancel", self.dismiss))
        buttons.add_widget(action("Apply changes" if component else "Use curve", self.apply, primary=True))
        body.add_widget(buttons)
        self._preview = Clock.create_trigger(self.preview, .15)
        self._layout = Clock.create_trigger(self.refresh_csv, .15)
        self.raw.bind(text=lambda *_: self._layout())
        self.delimiter.bind(text=self.columns)
        self.header.bind(text=self.columns)
        for field in (self.wave, self.response, self.unit, self.scale, self.name, self.reference):
            field.bind(text=lambda *_: self._preview())
        if component:
            self.restore_component(component)

    def restore_component(self, component):
        saved = component.csv_input
        if saved is None:
            # Older calibrations kept only sorted nm values and fractional efficiencies.
            factor = 100 if component.scale == "Percent" else 1
            self.raw.text = "Wavelength (nm),Response\n" + "\n".join(
                f"{w},{value * factor}" for w, value in component.points)
            self.guess_layout()
        else:
            self.raw.text = saved.text
            self.delimiter.text = {",": "Comma", ";": "Semicolon", "\t": "Tab"}[saved.delimiter]
            self.header.text = str(saved.header_row)
            self.unit.text = saved.unit
            self.columns()
            self.wave.text = self.wave.values[saved.wavelength_column]
            self.response.text = self.response.values[saved.response_column]
        self._detect_new_csv = False
        self._layout.cancel()
        self.preview()

    def refresh_csv(self, *_):
        if self._detect_new_csv:
            self.guess_layout()
        else:
            self.columns()

    @property
    def separator(self):
        return {"Comma": ",", "Semicolon": ";", "Tab": "\t"}[self.delimiter.text]

    def guess_layout(self, *_):
        self._detect_new_csv = not bool(self.raw.text.strip())
        delimiter, header = detect_layout(self.raw.text)
        self.delimiter.text = {",": "Comma", ";": "Semicolon", "\t": "Tab"}[delimiter]
        self.header.text = str(header)
        self.columns()

    def columns(self, *_):
        try:
            headings, _ = csv_rows(self.raw.text, self.separator, int(self.header.text))
        except ValueError:
            headings = []
        choices = [f"{i+1}. {name}" for i, name in enumerate(headings)]
        for field, keys, fallback in ((self.wave, ("wave", "lambda", "λ"), 0),
                                      (self.response, ("effic", "response", "transm", "reflect", "qe"), 1)):
            previous = field.text
            field.values = choices
            index = next((i for i, h in enumerate(headings) if any(k in h.casefold() for k in keys)), fallback)
            field.text = previous if previous in choices else (choices[index] if index < len(choices) else "")
        self._preview()

    def read(self, preview=False):
        if not self.wave.text or not self.response.text:
            raise ValueError("Select wavelength and response columns.")
        return import_component(self.raw.text, name=self.name.text or ("Preview" if preview else ""),
                                source=self.source or "Pasted CSV",
                                delimiter=self.separator, header_row=int(self.header.text),
                                wavelength_column=self.wave.values.index(self.wave.text),
                                response_column=self.response.values.index(self.response.text),
                                unit=self.unit.text, scale=self.scale.text, probe=self.probe.active,
                                reference_nm=float(self.reference.text) if self.scale.text == "Relative" and self.reference.text.strip() else None)

    @staticmethod
    def gap_text(component):
        return "\n".join(f"{a:.12g}–{b:.12g} nm ({b-a:.12g} nm gap)" for a, b in component.gaps)

    @staticmethod
    def gap_count(count):
        return f"{count} {'gap' if count == 1 else 'gaps'} over 5 nm"

    def preview(self, *_):
        try:
            component = self.read(preview=True)
        except ValueError as exc:
            self.plot.set_curve(None)
            self.status.text = self.error_text(exc) if self.raw.text else "Choose a file or paste a curve."
            self.gap_list.height = 0
            self.gap_list.text = ""
            return
        gaps = component.gaps
        self.plot.set_curve(component)
        self.status.text = (f"{component.points[0][0]:g}–{component.points[-1][0]:g} nm · "
                            f"{len(component.points)} samples · {self.gap_count(len(gaps))}")
        self.gap_list.text = self.gap_text(component)
        self.gap_list.height = min(len(gaps), 4)*dp(24) + (dp(12) if gaps else 0)

    @staticmethod
    def error_text(error):
        if isinstance(error, ValidationError):
            return error.errors(include_input=False)[0]["msg"]
        return str(error)

    def apply(self):
        if self._layout.is_triggered:
            self._layout.cancel()
            self.refresh_csv()
        try:
            component = self.read()
            if not self.commit(component):
                self.status.text = "Could not save this curve. Check the application notice and retry."
                return
        except ValueError as exc:
            self.status.text = self.error_text(exc)
            return
        self.dismiss()

    def load_file(self, path):
        raw = path.read_bytes()
        if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
            data = raw.decode("utf-16")
        else:
            try:
                data = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                data = raw.decode("cp1252")
        self.source = path.name
        self.file_button.text = path.name
        if not self.name.text.strip():
            self.name.text = path.stem
        self._detect_new_csv = True
        self.raw.text = data
        self._layout()

    def browse(self):
        if sys.platform == "win32":
            try:
                path = choose_component_response_path()
            except OSError as exc:
                self.status.text = f"Could not open the file picker: {exc}"
                return
            if path is not None:
                self._load_selected_file(path)
            return

        chooser = FileChooserListView(filters=["*.csv", "*.CSV", "*.tsv", "*.txt", "*"])
        box = BoxLayout(orientation="vertical")
        box.add_widget(chooser)
        popup = Popup(title="Choose a component response file", content=box, size_hint=(.88, .86))

        def choose():
            if not chooser.selection:
                return
            self._load_selected_file(Path(chooser.selection[0]))
            popup.dismiss()

        buttons = row()
        buttons.add_widget(action("Cancel", popup.dismiss))
        buttons.add_widget(action("Open", choose))
        box.add_widget(buttons)
        popup.open()

    def _load_selected_file(self, path):
        try:
            self.load_file(path)
        except (UnicodeError, OSError) as exc:
            self.status.text = f"Could not read CSV: {exc}"


class OpticalPanel(BoxLayout):
    def __init__(self, app, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, spacing=dp(5), **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.app = app
        self.expanded = set()
        self.selected = None
        self.rows = column()
        top = row()
        top.add_widget(label("Optical components", bold=True))
        self.add_button = fixed(action("+ Add component", lambda: self.open_import(None), primary=True), 148)
        top.add_widget(self.add_button)
        self.add_widget(top)
        self.add_widget(self.rows)
        self.editor_host = column()
        self.add_widget(self.editor_host)
        self.status = label("")
        controls = row()
        controls.add_widget(label("Pixel correction factors", bold=True))
        controls.add_widget(fixed(label("Go to pixel"), 75))
        self.jump = fixed(entry(input_filter="int", hint_text="Pixel"), 68)
        self.jump.bind(on_text_validate=lambda *_: self.go())
        controls.add_widget(self.jump)
        controls.add_widget(fixed(action("Go", self.go), 48))
        self.add_widget(controls)
        self.add_widget(self.status)
        headings = row()
        surface(headings, (.87, .87, .82, 1))
        for title in ("Detector pixel", "Wavelength (nm)", "Combined response", "Correction factor"):
            headings.add_widget(label(title, bold=True, font_size="13sp"))
        self.add_widget(headings)
        self.table = RecycleView(size_hint_y=None, height=dp(210), do_scroll_x=False, bar_width=dp(8))
        layout = RecycleBoxLayout(orientation="vertical", default_size=(None, ROW),
                                  default_size_hint=(1, None), size_hint_y=None)
        layout.bind(minimum_height=layout.setter("height"))
        self.table.add_widget(layout)
        self.table.viewclass = PixelRow
        self.add_widget(self.table)

    def config(self):
        return self.app.runtime.state_manager.get_calibration_config()

    @staticmethod
    def mapped(config):
        return config.apply_wavelength_mapping and has_saved_wavelength_mapping(config)

    def open_import(self, index):
        config = self.config()
        if self.mapped(config):
            self.close_editor()
            def remove():
                if self.remove(index):
                    self.close_editor()
            editor = ComponentImport(None if index is None else config.optical_components[index],
                                     lambda c: self.replace(index, c), self.close_editor,
                                     remove if index is not None else None,
                                     config.quantum_efficiency_normalization_wavelength_nm)
            self.editor_host.add_widget(editor)
            self.rows.disabled = self.add_button.disabled = True

    def close_editor(self):
        self.editor_host.clear_widgets()
        self.rows.disabled = False
        self.add_button.disabled = not self.mapped(self.config())

    def replace(self, index, component):
        config = self.config()
        if not self.mapped(config):
            raise ValueError("Enable a fitted wavelength map before editing components.")
        if index is None:
            config.optical_components.append(component)
        else:
            component.enabled = config.optical_components[index].enabled
            config.optical_components[index] = component
        if component.enabled and component.probe:
            for other in config.optical_components:
                if other is not component and other.probe:
                    other.enabled = False
        return self.app._save_qe_change(config, "optical_components")

    def toggle(self, index, enabled):
        config = self.config()
        if not self.mapped(config):
            return
        component = config.optical_components[index]
        if enabled and component.probe:
            for other in config.optical_components:
                if other.probe:
                    other.enabled = False
        component.enabled = enabled
        self.app._save_qe_change(config, "optical_components")

    def remove(self, index):
        config = self.config()
        if self.mapped(config):
            config.optical_components.pop(index)
            if self.app._save_qe_change(config, "optical_components"):
                self.expanded.clear()
                return True
        return False

    def toggle_gaps(self, index):
        self.expanded.symmetric_difference_update({index})
        self.refresh_rows(self.config())

    def refresh_rows(self, config):
        self.rows.clear_widgets()
        mapped = self.mapped(config)
        device = self.app.runtime.state_manager.get_user_config().device
        indices = range(device.effective_start_index, device.effective_start_index + device.effective_sample_count)
        wavelengths = indices_to_wavelengths(indices, config.effective_wavelength_coefficients)
        if not mapped and self.editor_host.children:
            self.close_editor()
        self.add_button.disabled = not mapped or bool(self.editor_host.children)
        for i, c in enumerate(config.optical_components):
            controls = row()
            surface(controls, CREAM if c.enabled else STRIPE)
            controls.height = dp(54)
            controls.padding = (dp(8), dp(3))
            name_label = label(c.name, bold=True, shorten=True)
            name_label.size_hint_x = .55
            name_label.pos_hint = {"center_y": .5}
            controls.add_widget(name_label)
            switch = fixed(SettingSwitch(text="", active=c.enabled, height=ROW, disabled=not mapped), 92)
            switch.pos_hint = {"center_y": .5}
            switch.bind(active=lambda w, v, index=i: self.toggle(index, v))
            lo, hi = c.points[0][0], c.points[-1][0]
            stats = f"{lo:g}–{hi:g} nm · {len(c.points)} samples"
            if mapped and len(wavelengths):
                visible = (wavelengths >= lo-4*np.spacing(lo)) & (wavelengths <= hi+4*np.spacing(hi))
                stats += f" · {np.count_nonzero(visible):,}/{len(visible):,} pixels covered"
            metadata = label(f"{c.source}\n{stats}", font_size="13sp")
            metadata.height = dp(48)
            controls.add_widget(metadata)
            replace = fixed(action("Edit curve", lambda index=i: self.open_import(index)), 100)
            replace.disabled = not mapped
            replace.pos_hint = {"center_y": .5}
            controls.add_widget(replace)
            controls.add_widget(switch)
            self.rows.add_widget(controls)
            gaps = c.gaps
            if gaps:
                self.rows.add_widget(fixed(action(ComponentImport.gap_count(len(gaps)), lambda index=i: self.toggle_gaps(index)), 170))
                if i in self.expanded:
                    self.rows.add_widget(TextInput(text=ComponentImport.gap_text(c), readonly=True,
                                                   size_hint_y=None, height=min(len(gaps), 5)*dp(24)+dp(12),
                                                   background_color=CREAM))

    def refresh(self, config):
        self.refresh_rows(config)
        device = self.app.runtime.state_manager.get_user_config().device
        self.first = device.effective_start_index
        indices = np.arange(self.first, self.first + device.effective_sample_count)
        mapped = self.mapped(config)
        wavelengths = indices_to_wavelengths(indices, config.effective_wavelength_coefficients)
        response = pixel_response(config, wavelengths, MIN_NORMALIZED_QE_RESPONSE)
        if not config.optical_components and config.quantum_efficiency_points and mapped:
            response.relative = CalibrationManager(config).build_quantum_efficiency_curve(wavelengths)
            if config.apply_quantum_efficiency_correction:
                response.factors = 1 / response.relative
        self.status.text = ("Enable a fitted wavelength map to use optical correction." if not mapped else
                            "Check the reference wavelength on the relative-response component." if not response.valid_reference else
                            f"{len(indices):,} active pixels · detector indices {self.first}–{self.first+len(indices)-1}")
        self.selected = self.selected if self.selected in range(self.first, self.first+len(indices)) else self.first
        self.jump.text = str(self.selected)
        data = []
        for i, (pixel, w, r, f) in enumerate(zip(indices, wavelengths, response.relative, response.factors)):
            factor = f"{f:.5g} ×"
            if not mapped:
                factor = "—"
            elif config.apply_quantum_efficiency_correction:
                if not response.covered[i]:
                    factor = "Outside coverage"
                elif not response.valid_reference:
                    factor = "Check reference"
                elif r == 0:
                    factor += " (zero response)"
            data.append({"values": (str(pixel), f"{w:.2f}" if mapped else "—",
                                    f"{r:.5g}" if np.isfinite(r) else "—", factor),
                         "selected": pixel == self.selected})
        self.table.data = data

    def go(self):
        try:
            pixel = int(self.jump.text)
        except ValueError:
            pixel = -1
        index = pixel - self.first
        if not 0 <= index < len(self.table.data):
            self.app.set_notice(f"Enter a detector pixel from {self.first} to {self.first+len(self.table.data)-1}.")
            return
        for target, selected in ((self.selected-self.first, False), (index, True)):
            self.table.data[target] = dict(self.table.data[target], selected=selected)
        self.selected = pixel
        extent = len(self.table.data)*ROW-self.table.height
        self.table.scroll_y = max(0., 1-index*ROW/extent) if extent > 0 else 1.
