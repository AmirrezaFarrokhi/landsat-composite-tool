"""Create Landsat true-color and false-color composites."""

from __future__ import annotations

from pathlib import Path
from typing import Mapping

import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import ColorInterp


REQUIRED_BANDS = ("blue", "green", "red", "nir")


def _read_aligned_bands(
    band_paths: Mapping[str, str | Path],
) -> tuple[dict[str, np.ndarray], np.ndarray, dict]:
    """Read four single-band rasters and verify that their grids match."""
    missing = [name for name in REQUIRED_BANDS if name not in band_paths]
    if missing:
        raise ValueError(f"Missing required band path(s): {', '.join(missing)}")

    arrays: dict[str, np.ndarray] = {}
    valid_mask: np.ndarray | None = None
    reference_profile: dict | None = None
    reference_transform = None
    reference_crs = None
    reference_shape = None

    for name in REQUIRED_BANDS:
        path = Path(band_paths[name]).expanduser()
        if not path.is_file():
            raise FileNotFoundError(f"{name.upper()} band file not found: {path}")

        try:
            with rasterio.open(path) as src:
                if src.count != 1:
                    raise ValueError(
                        f"{name.upper()} input must be a single-band GeoTIFF; "
                        f"found {src.count} bands in {path}."
                    )
                if src.crs is None:
                    raise ValueError(
                        f"{name.upper()} band has no CRS. Provide georeferenced "
                        "rasters with a defined coordinate reference system."
                    )

                data = src.read(1, masked=True)
                values = np.asarray(data.data, dtype=np.float32)
                band_valid = (~np.ma.getmaskarray(data)) & np.isfinite(values)

                if reference_profile is None:
                    reference_profile = src.profile.copy()
                    reference_transform = src.transform
                    reference_crs = src.crs
                    reference_shape = values.shape
                    valid_mask = band_valid.copy()
                else:
                    if values.shape != reference_shape:
                        raise ValueError(
                            f"Grid mismatch for {name.upper()}: expected "
                            f"{reference_shape}, received {values.shape}."
                        )
                    if src.crs != reference_crs:
                        raise ValueError(
                            f"CRS mismatch for {name.upper()}: all input bands "
                            "must use the same coordinate reference system."
                        )
                    if not src.transform.almost_equals(reference_transform):
                        raise ValueError(
                            f"Transform mismatch for {name.upper()}: all input "
                            "bands must have the same pixel grid and alignment."
                        )
                    assert valid_mask is not None
                    valid_mask &= band_valid

                arrays[name] = values

        except rasterio.errors.RasterioError as exc:
            raise ValueError(
                f"Could not read {name.upper()} band '{path}': {exc}"
            ) from exc

    assert valid_mask is not None and reference_profile is not None
    if not np.any(valid_mask):
        raise ValueError(
            "The four bands have no overlapping valid pixels. Check their NoData "
            "metadata, coverage, and alignment."
        )

    return arrays, valid_mask, reference_profile


def _stretch_channel(
    values: np.ndarray,
    valid_mask: np.ndarray,
    lower_percentile: float,
    upper_percentile: float,
    gamma: float,
) -> np.ndarray:
    """Stretch a raster channel to uint8 using valid pixels only."""
    if not (0 <= lower_percentile < upper_percentile <= 100):
        raise ValueError("Percentiles must satisfy 0 <= lower < upper <= 100.")
    if gamma <= 0:
        raise ValueError("Gamma must be greater than zero.")

    valid_values = values[valid_mask]
    if valid_values.size == 0:
        raise ValueError("Cannot stretch a channel without valid pixels.")

    low, high = np.percentile(
        valid_values,
        [lower_percentile, upper_percentile],
    )
    if not np.isfinite(low) or not np.isfinite(high) or high <= low:
        raise ValueError(
            "The selected percentile range has no contrast. Try different "
            "percentiles or inspect the input band."
        )

    normalized = np.clip((values - low) / (high - low), 0.0, 1.0)
    if gamma != 1.0:
        normalized = np.power(normalized, 1.0 / gamma)

    channel = np.rint(normalized * 255.0).astype(np.uint8)
    channel[~valid_mask] = 0
    return channel


def _write_rgba_outputs(
    rgba: np.ndarray,
    reference_profile: dict,
    png_path: Path,
    tif_path: Path,
    descriptions: tuple[str, str, str],
) -> None:
    """Write a transparent PNG preview and georeferenced RGBA GeoTIFF."""
    png_path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, mode="RGBA").save(png_path, format="PNG")

    profile = reference_profile.copy()
    profile.update(
        driver="GTiff",
        count=4,
        dtype="uint8",
        nodata=None,
        compress="deflate",
        photometric="RGB",
    )

    with rasterio.open(tif_path, "w", **profile) as dst:
        dst.write(np.moveaxis(rgba, 2, 0))
        dst.colorinterp = (
            ColorInterp.red,
            ColorInterp.green,
            ColorInterp.blue,
            ColorInterp.alpha,
        )
        for index, description in enumerate((*descriptions, "Alpha"), start=1):
            dst.set_band_description(index, description)


def create_composites(
    band_paths: Mapping[str, str | Path],
    output_dir: str | Path = "outputs",
    prefix: str = "landsat",
    percentiles: tuple[float, float] = (2.0, 98.0),
    gamma: float = 1.0,
) -> dict[str, Path]:
    """Create true-color and false-color outputs from Landsat 8/9 B2-B5.

    Parameters
    ----------
    band_paths:
        Mapping with the keys blue, green, red, and nir. For Landsat 8/9 OLI
        these correspond to B2, B3, B4, and B5.
    output_dir:
        Destination directory for PNG and GeoTIFF files.
    prefix:
        Filename prefix used for all outputs.
    percentiles:
        Lower and upper percentile values used independently for each channel.
    gamma:
        Gamma correction value. A value of 1.0 leaves gamma unchanged.

    Returns
    -------
    dict[str, pathlib.Path]
        Paths for the four generated files.
    """
    if not prefix or Path(prefix).name != prefix:
        raise ValueError("Prefix must be a non-empty filename component.")
    if len(percentiles) != 2:
        raise ValueError("Exactly two percentile values are required.")

    arrays, valid_mask, reference_profile = _read_aligned_bands(band_paths)
    lower, upper = float(percentiles[0]), float(percentiles[1])

    # Landsat 8/9 OLI natural color: R=B4, G=B3, B=B2.
    true_color = np.stack(
        [
            _stretch_channel(arrays["red"], valid_mask, lower, upper, gamma),
            _stretch_channel(arrays["green"], valid_mask, lower, upper, gamma),
            _stretch_channel(arrays["blue"], valid_mask, lower, upper, gamma),
        ],
        axis=-1,
    )

    # Landsat 8/9 OLI color infrared: R=B5 (NIR), G=B4, B=B3.
    false_color = np.stack(
        [
            _stretch_channel(arrays["nir"], valid_mask, lower, upper, gamma),
            _stretch_channel(arrays["red"], valid_mask, lower, upper, gamma),
            _stretch_channel(arrays["green"], valid_mask, lower, upper, gamma),
        ],
        axis=-1,
    )

    alpha = np.where(valid_mask, 255, 0).astype(np.uint8)
    output_root = Path(output_dir).expanduser()
    output_root.mkdir(parents=True, exist_ok=True)

    outputs = {
        "true_color_png": output_root / f"{prefix}_true_color.png",
        "false_color_png": output_root / f"{prefix}_false_color.png",
        "true_color_geotiff": output_root / f"{prefix}_true_color_rgba.tif",
        "false_color_geotiff": output_root / f"{prefix}_false_color_rgba.tif",
    }

    _write_rgba_outputs(
        np.dstack((true_color, alpha)),
        reference_profile,
        outputs["true_color_png"],
        outputs["true_color_geotiff"],
        ("Red (B4)", "Green (B3)", "Blue (B2)"),
    )
    _write_rgba_outputs(
        np.dstack((false_color, alpha)),
        reference_profile,
        outputs["false_color_png"],
        outputs["false_color_geotiff"],
        ("NIR (B5)", "Red (B4)", "Green (B3)"),
    )

    return outputs
