import sys
sys.exit("Archived reference (Feb 2026 hotfix, already applied) - do not run. "
         "The live tool is fieldpick/swap.py.")

import pandas as pd
import logging
from frametools import swap_rows_by_slot

logging.basicConfig(
    format="%(asctime)s %(levelname)s\t%(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    level=logging.INFO,
)
logger = logging.getLogger()


# Load calendar from the correct location (parent data directory)
logger.info("Loading calendar data")
import os
# Re-anchored when archived: one extra dirname since this file moved into archive/.
base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
save_file = os.path.join(base_dir, "data", "calendar.pkl")
cFrame = pd.read_pickle(save_file)
print(f"Loaded {len(cFrame)} slots from {save_file}")


# 1. Move AA-719 (slot 51, Week 1 Friday 3/13 at Fort Scott South Diamond AA_07 vs AA_04)
#    to unassigned slot 263 (Week 5 Friday 4/10 at Fort Scott South Diamond)
swap_rows_by_slot(cFrame, 51, 263, safe=False)

# 2. Swap MAJ-472 (slot 44) with MAJ-481 (slot 49)
swap_rows_by_slot(cFrame, 44, 49)


# Save to the correct location
cFrame.to_pickle(save_file)
logger.info(f"Saved {len(cFrame)} slots to {save_file}")
