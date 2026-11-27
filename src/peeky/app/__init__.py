r"""Start and backbone: entry point, logging, file locations.

- ``main``: loads settings, starts sensors, capture, overlay, tray and hotkeys, shuts
  everything down
- ``controller``: ``AppController``, the one place that changes settings at runtime (M4)
- ``logs``: loguru setup
- ``paths``: %APPDATA%\Peeky and vendor/

Deliberately no re-exports here: ``app`` imports every other module, so importing
``main`` from this package would create import cycles.
"""
