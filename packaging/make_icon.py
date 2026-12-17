"""Write the app icon (.ico) from the same drawing the tray uses."""

import sys
from pathlib import Path

from homepod_link.tray import make_app_icon

out = Path(sys.argv[1])
out.parent.mkdir(parents=True, exist_ok=True)
sizes = [16, 24, 32, 48, 64, 128, 256]
make_app_icon(256).save(out, sizes=[(s, s) for s in sizes])
print(out)
