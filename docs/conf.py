# Configuration file for the Sphinx documentation builder.
# https://www.sphinx-doc.org/en/master/usage/configuration.html

import os
import tomllib

CUR_PATH = os.path.dirname(os.path.abspath(__file__))

project = "knork"
copyright = "2026, Mahmoud Hashemi"
author = "Mahmoud Hashemi"

with open(os.path.join(CUR_PATH, "..", "pyproject.toml"), "rb") as f:
    release = tomllib.load(f)["project"]["version"]
version = release

extensions = ["myst_parser"]
myst_heading_anchors = 3
exclude_patterns = ["_build", "2026-12-18_founding-prompts.md"]

html_theme = "sphinx_rtd_theme"
