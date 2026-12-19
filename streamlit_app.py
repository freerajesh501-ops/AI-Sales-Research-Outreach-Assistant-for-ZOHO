"""Entry point for Streamlit Community Cloud, which looks for streamlit_app.py by default.
It simply runs app.py."""

import runpy
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
