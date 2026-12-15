"""Reference dimensions of the silver layer.

NASA publishes its code lists on a web page, not as a file. So we typed these two small
tables from that page, and we say so (source: "Active Fire Data Attributes for MODIS and VIIRS",
earthdata.nasa.gov, read on 13 Dec 2026).
"""
from __future__ import annotations

import pyarrow as pa

from . import storage

SOURCE = "NASA FIRMS attribute page (earthdata.nasa.gov), read on 2026-12-13; typed by us"

DIM_SATELLITE = pa.table({
    "satellite_code": ["N", "N20", "N21"],
    "satellite_name": ["Suomi NPP", "NOAA-20", "NOAA-21"],
    "name_before_launch": [None, "JPSS-1", "JPSS-2"],
    "used_in_this_project": [False, True, False],
    "source": [SOURCE] * 3,
})

DIM_DETECTION_TYPE = pa.table({
    "type_code": ["0", "1", "2", "3"],
    "type_label": ["presumed vegetation fire", "active volcano", "other static land source", "offshore"],
    "is_vegetation_fire": [True, False, False, False],
    "source": [SOURCE] * 4,
})

DIMENSIONS = {"silver/dim_satellite": DIM_SATELLITE, "silver/dim_detection_type": DIM_DETECTION_TYPE}


def ensure_dimensions(run=None) -> dict[str, int]:
    """Create the two reference tables if they do not exist or if their content changed."""
    versions = {}
    for name, data in DIMENSIONS.items():
        if storage.table_exists(name) and storage.open_table(name).to_pyarrow_table().equals(data):
            versions[name] = storage.open_table(name).version()
            continue
        versions[name] = storage.write_table(name, data, mode="overwrite", schema_mode="overwrite",
                                             note="reference table typed from NASA's code list")
        if run is not None:
            run.lineage("reference: NASA code list (typed by us)", None, name, versions[name], "OVERWRITE", data.num_rows)
    return versions
