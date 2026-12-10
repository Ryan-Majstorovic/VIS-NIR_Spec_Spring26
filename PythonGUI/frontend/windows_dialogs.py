from __future__ import annotations

import ctypes
from ctypes import wintypes
from pathlib import Path


class _OpenFileName(ctypes.Structure):
    _fields_ = [
        ("lStructSize", wintypes.DWORD),
        ("hwndOwner", wintypes.HWND),
        ("hInstance", wintypes.HINSTANCE),
        ("lpstrFilter", wintypes.LPCWSTR),
        ("lpstrCustomFilter", wintypes.LPWSTR),
        ("nMaxCustFilter", wintypes.DWORD),
        ("nFilterIndex", wintypes.DWORD),
        ("lpstrFile", wintypes.LPWSTR),
        ("nMaxFile", wintypes.DWORD),
        ("lpstrFileTitle", wintypes.LPWSTR),
        ("nMaxFileTitle", wintypes.DWORD),
        ("lpstrInitialDir", wintypes.LPCWSTR),
        ("lpstrTitle", wintypes.LPCWSTR),
        ("Flags", wintypes.DWORD),
        ("nFileOffset", wintypes.WORD),
        ("nFileExtension", wintypes.WORD),
        ("lpstrDefExt", wintypes.LPCWSTR),
        ("lCustData", wintypes.LPARAM),
        ("lpfnHook", ctypes.c_void_p),
        ("lpTemplateName", wintypes.LPCWSTR),
        ("pvReserved", ctypes.c_void_p),
        ("dwReserved", wintypes.DWORD),
        ("FlagsEx", wintypes.DWORD),
    ]


_OFN_OVERWRITEPROMPT = 0x00000002
_OFN_NOCHANGEDIR = 0x00000008
_OFN_PATHMUSTEXIST = 0x00000800
_OFN_FILEMUSTEXIST = 0x00001000
_OFN_EXPLORER = 0x00080000


def choose_session_zip_path(suggested_name: str) -> Path | None:
    """Show the Windows Save As dialog on the application's UI thread."""
    return _choose_path(ctypes.windll.comdlg32.GetSaveFileNameW, "Export Session",
                        "ZIP archives (*.zip)\0*.zip\0\0", _OFN_OVERWRITEPROMPT, suggested_name, "zip")


def choose_spectrum_csv_path(suggested_name: str) -> Path | None:
    return _choose_path(ctypes.windll.comdlg32.GetSaveFileNameW, "Download Single CSV",
                        "CSV files (*.csv)\0*.csv\0\0", _OFN_OVERWRITEPROMPT, suggested_name, "csv")


def choose_component_response_path() -> Path | None:
    """Open a single response file using the Windows common file dialog."""
    return _choose_path(ctypes.windll.comdlg32.GetOpenFileNameW, "Open component response file",
                        "CSV files (*.csv)\0*.csv\0Tab-separated or text files (*.tsv, *.txt)\0*.tsv;*.txt\0"
                        "All files (*.*)\0*.*\0\0", _OFN_FILEMUSTEXIST)


def _choose_path(dialog, title: str, filters: str, flags: int,
                 suggested_name: str = "", default_extension: str | None = None, *, hook=None) -> Path | None:
    active_window = ctypes.windll.user32.GetActiveWindow
    active_window.argtypes = []
    active_window.restype = wintypes.HWND

    dialogs = ctypes.windll.comdlg32
    dialog.argtypes = [ctypes.POINTER(_OpenFileName)]
    dialog.restype = wintypes.BOOL
    extended_error = dialogs.CommDlgExtendedError
    extended_error.argtypes = []
    extended_error.restype = wintypes.DWORD

    filename = ctypes.create_unicode_buffer(suggested_name, 32768)
    options = _OpenFileName(
        lStructSize=ctypes.sizeof(_OpenFileName),
        hwndOwner=active_window(),
        lpstrFilter=filters,
        nFilterIndex=1,
        lpstrFile=ctypes.cast(filename, wintypes.LPWSTR),
        nMaxFile=len(filename),
        lpstrTitle=title,
        Flags=_OFN_EXPLORER | _OFN_PATHMUSTEXIST | _OFN_NOCHANGEDIR | flags,
        lpstrDefExt=default_extension,
    )
    if hook is not None:
        options.Flags |= 0x20  # OFN_ENABLEHOOK
        options.lpfnHook = ctypes.cast(hook, ctypes.c_void_p)
    if dialog(ctypes.byref(options)):
        return Path(filename.value)
    error = extended_error()
    if error:
        raise OSError(f"Windows dialog '{title}' failed (0x{error:04X}).")
    return None
