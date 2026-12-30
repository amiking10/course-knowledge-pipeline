"""Use the same Tk lifecycle as the desktop app. A new window shares one interpreter."""
import pytest


@pytest.fixture(scope="session")
def tk_session():
    import tkinter as tk
    root = tk.Tk()
    root.withdraw()
    try:
        yield root
    finally:
        root.destroy()
