r"""Start and backbone: entry point, logging, file locations.

- ``main``: starts logging, sensors and the overlay, shuts everything down
- ``logs``: loguru setup
- ``paths``: %APPDATA%\Peeky and vendor/

Deliberately no re-exports here: ``app`` imports every other module, so importing
``main`` from this package would create import cycles.
"""
