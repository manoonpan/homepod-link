"""PyInstaller entry point for the tray app (tray.py uses relative imports)."""

import sys

from homepod_link.tray import main

sys.exit(main())
