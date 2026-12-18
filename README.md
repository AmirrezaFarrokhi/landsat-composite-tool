# Landsat Composite Tool

![Tests](https://github.com/AmirrezaFarrokhi/landsat-composite-tool/actions/workflows/tests.yml/badge.svg)

A Python command-line tool for creating **true-color** and **false-color (color-infrared)** composites from four aligned Landsat 8/9 raster bands.

The tool reads the blue (B2), green (B3), red (B4), and near-infrared (B5) bands, applies a configurable percentile contrast stretch, and writes georeferenced RGBA GeoTIFFs and transparent-background PNG previews.

> **Scope:** This is a display/compositing utility. It does not download imagery, perform atmospheric correction, convert digital numbers to reflectance, or replace a complete remote-sensing workflow.

## Band combinations

| Output | Red channel | Green channel | Blue channel | Use |
|---|---|---|---|---|
| True color | B4 (Red) | B3 (Green) | B2 (Blue) | Natural-color appearance |
| False color / color infrared | B5 (NIR) | B4 (Red) | B3 (Green) | Vegetation and land-cover interpretation |

The mapping above is for Landsat 8/9 OLI. Use bands from the **same scene** with matching CRS, dimensions, pixel size, and grid alignment.

## Features

- Creates true-color and false-color composites in one run.
- Uses a shared valid-data mask across all four input bands.
- Validates CRS, dimensions, and affine-transform alignment.
- Supports configurable percentile stretch and gamma adjustment.
- Writes RGBA GeoTIFFs that preserve source georeferencing.
- Writes PNG previews with transparent invalid pixels.
- Includes automated tests using temporary synthetic rasters; no satellite imagery is bundled.

## Requirements

- Python 3.10+
- NumPy
- Rasterio
- Pillow

## Installation

Clone the repository:

~~~bash
git clone https://github.com/AmirrezaFarrokhi/landsat-composite-tool.git
cd landsat-composite-tool
python -m venv .venv
~~~

Activate the environment:

**Windows PowerShell**
~~~powershell
.venv\Scripts\Activate.ps1
~~~

**macOS / Linux**
~~~bash
source .venv/bin/activate
~~~

Install the package:

~~~bash
python -m pip install --upgrade pip
python -m pip install -e .
~~~

## Usage

Prepare four single-band GeoTIFF files from the same Landsat 8/9 scene. Each band must be georeferenced and aligned to the same grid.

~~~bash
landsat-composite \
  --blue path/to/LC09_B2.tif \
  --green path/to/LC09_B3.tif \
  --red path/to/LC09_B4.tif \
  --nir path/to/LC09_B5.tif \
  --output-dir outputs \
  --prefix scene_20230712 \
  --percentiles 2 98 \
  --gamma 1.0
~~~

You can also run the tool as a Python module:

~~~bash
python -m landsat_composite --blue B2.tif --green B3.tif --red B4.tif --nir B5.tif
~~~

### Generated files

The command creates the output directory when needed and writes:

- **scene_true_color.png**
- **scene_false_color.png**
- **scene_true_color_rgba.tif**
- **scene_false_color_rgba.tif**

The PNGs are convenient previews. The GeoTIFFs contain red, green, blue, and alpha bands and retain the source CRS and affine transform.

## Stretch and gamma

- **Percentiles:** The default 2–98 stretch is calculated from valid pixels for each output channel. Adjust the values for the scene and your visualization goal.
- **Gamma:** A value of 1.0 disables gamma adjustment. Values above or below 1 change display brightness after normalization.
- **NoData:** Pixels invalid in any of the four input bands are transparent in both output formats.
- **Display values:** Stretching changes displayed pixel values. It is not a calibrated reflectance product and should not be used for quantitative spectral analysis.

For visual comparison between scenes, use consistent stretch settings. For quantitative comparison, use appropriately calibrated reflectance data and a documented processing workflow.

## Input data checklist

1. Use the matching B2, B3, B4, and B5 files from one Landsat 8/9 scene.
2. Do not mix scenes, acquisition dates, sensors, projections, or resolutions.
3. If you resample or reproject bands, apply a consistent workflow so every band shares the same grid.
4. Confirm that NoData / fill values are correctly recorded in the GeoTIFF metadata.
5. The tool reads stored raster values. It does not apply Landsat scale factors or atmospheric correction.

## Tests

Install development dependencies and run the test suite:

~~~bash
python -m pip install -e ".[dev]"
python -m pytest
~~~

The tests create small temporary GeoTIFFs and check output generation, georeferencing, missing inputs, alignment validation, and empty valid-data overlap.

## Project structure

~~~text
landsat-composite-tool/
├── src/
│   └── landsat_composite/
│       ├── __init__.py
│       ├── __main__.py
│       ├── cli.py
│       └── compositing.py
├── tests/
│   └── test_compositing.py
├── .github/
│   └── workflows/
│       └── tests.yml
├── pyproject.toml
├── requirements.txt
└── README.md
~~~

## Project status

**Version 0.1.0 — initial educational release.**

This repository is intended as a foundation for further geospatial programming work, including additional band combinations, batch processing, raster masks, and visualization options.

## Author

**Amirreza Farrokhi**  
Surveying Engineering · GIS · Remote Sensing · Geospatial Python

- GitHub: [@AmirrezaFarrokhi](https://github.com/AmirrezaFarrokhi)
- LinkedIn: [Amirreza Farrokhi](https://www.linkedin.com/in/amirreza-farrokhi-875300457/)
