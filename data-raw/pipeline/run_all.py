"""Run the catalogue pipeline end to end.

Steps (each script describes its own inputs and outputs)
    src/harvest_full.py           DataCite harvest; only with --harvest (replaces data/raw_full)
    src/curate_web.py             web resources from re3data and the curated list; only with --harvest
    src/inputs.py                 library list and scidata_miner records into data/inputs; with --harvest or --inputs
    src/taxonomy.py               genus-to-group dictionary and accepted species per group (GBIF Backbone)
    src/build_full.py             screening, merging, classification, coverage checks, summary tables
    src/validation_assess.py      in-scope shares from the assessed validation sample
    src/recount.py                recount of the harvest and the catalogue with separate code
    src/package_data.py           example subset and client list for the R package
    package/run_example.R         package example on the full catalogue (needs R and the installed package)
    src/figures.py                figures
    src/validation_page.py        labelling form of the validation sample (HTML)
    src/environment.py            versions of Python, R and the packages (logs/environment.txt)
Run
    python run_all.py              rebuild from the saved harvest and web table (reproduces the reported numbers)
    python run_all.py --harvest    new harvest and link checks, then rebuild (numbers change with the registry)
    python run_all.py --inputs     copy the library list and scidata_miner records again, then rebuild
The library of datasets is read from LIBRARY_ROOT (default: the parent of this folder) by src/inputs.py only.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent

if __name__ == "__main__":
    steps = ([[sys.executable, "src/harvest_full.py"], [sys.executable, "src/curate_web.py"]]
             if "--harvest" in sys.argv else [])
    steps += [[sys.executable, "src/inputs.py"]] if ("--harvest" in sys.argv or "--inputs" in sys.argv) else []
    steps += [[sys.executable, s] for s in ["src/taxonomy.py", "src/build_full.py", "src/validation_assess.py", "src/recount.py",
                                             "src/package_data.py"]]
    steps += [["Rscript", "package/run_example.R"], [sys.executable, "src/figures.py"],
              [sys.executable, "src/validation_page.py"], [sys.executable, "src/environment.py"]]
    for cmd in steps:
        print("Running", " ".join(cmd[1:]) if cmd[0] == sys.executable else " ".join(cmd), flush=True)
        subprocess.run(cmd, check=True, cwd=ROOT)
