from pathlib import Path


def test_top_level_menubar_disables_tearoff():
    """Tk top-level menus must disable tearoff, otherwise index 0 is a tearoff entry.

    On Windows/Tk, calling entryconfig(0, label=...) on a tearoff entry raises:
    TclError: unknown option "-label".
    """
    source = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")
    assert "self._menubar = tk.Menu(self.root, tearoff=0)" in source
    assert "self._menubar = tk.Menu(self.root)" not in source


def test_no_tuple_padding_in_tk_frame_constructor():
    """Tk Frame padx/pady options must be scalar; tuple padding belongs on pack/grid.

    On Windows/Tk, tk.Frame(..., pady=(4, 8)) raises:
    TclError: bad screen distance "4 8".
    """
    source = (Path(__file__).resolve().parent.parent / "FRED.py").read_text(encoding="utf-8")
    assert "tk.Frame(outer, bg=CLR_PANEL, padx=10, pady=(4, 8))" not in source
    assert "br = tk.Frame(outer, bg=CLR_PANEL, padx=10, pady=4)" in source
    assert "br.grid(row=1, column=0, sticky=\"ew\", pady=(4, 8))" in source
