"""Record the software environment of a catalogue build.

Writes the Python version and platform, the versions of the Python packages that the scripts import (with the GEOS,
GDAL and PROJ versions used by the maps), and, when R is installed, the R version and the versions of the packages
used by the biodatacat example.
Inputs
    the installed Python and R
Outputs
    logs/environment.txt
Run
    python src/environment.py
"""
import importlib.metadata
import pathlib
import platform
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGES = ["numpy", "pandas", "PyYAML", "openpyxl", "requests", "pycountry", "pycountry-convert", "geopandas",
            "shapely", "pyogrio", "matplotlib", "python-docx"]
R_PACKAGES = ["jsonlite", "curl", "testthat", "knitr", "rmarkdown", "shiny", "biodatacat"]


def main() -> None:
    lines = [f"Python {platform.python_version()} ({platform.python_implementation()})",
             f"Platform: {platform.system()} {platform.release()} {platform.machine()}", "", "Python packages:"]
    for p in PACKAGES:
        try:
            lines.append(f"{p}=={importlib.metadata.version(p)}")
        except importlib.metadata.PackageNotFoundError:
            lines.append(f"{p}: not installed")
    try:
        import pyogrio
        import shapely
        lines += ["", f"GEOS {shapely.geos_version_string}", f"GDAL {pyogrio.__gdal_version_string__}"]
        import pyproj
        lines.append(f"PROJ {pyproj.proj_version_str}")
    except ImportError as err:
        lines.append(f"spatial libraries: {err}")
    if shutil.which("Rscript"):
        expr = ("cat(R.version.string, '\\n'); for (p in c(" + ", ".join(f"'{p}'" for p in R_PACKAGES) + ")) "
                "cat(p, if (requireNamespace(p, quietly = TRUE)) as.character(packageVersion(p)) else 'not installed', "
                "'\\n')")
        res = subprocess.run(["Rscript", "-e", expr], capture_output=True, text=True, timeout=120)
        lines += ["", "R:"] + [x.strip() for x in res.stdout.splitlines() if x.strip()]
    out = ROOT / "logs" / "environment.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
