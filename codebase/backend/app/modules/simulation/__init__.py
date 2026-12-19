"""Backend side of the response simulator: reads the database and calls the pure simulator package."""
# Lets Python find codebase/simulator, which holds the marketlane_sim package
import sys
from pathlib import Path

# codebase/ is four levels above this file
SIMULATOR = Path(__file__).resolve().parents[4] / "simulator"
# Add it once
if str(SIMULATOR) not in sys.path:
    sys.path.insert(0, str(SIMULATOR))
