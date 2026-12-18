from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import rasterio
from PIL import Image
from rasterio.transform import from_origin

from landsat_composite.compositing import create_composites


def _write_band(
    path: Path,
    values: np.ndarray,
    *,
    transform=None,
    crs: str = "EPSG:32639",
    nodata: int = 0,
) -> None:
    transform = transform or from_origin(500000, 4000000, 30, 30)
    profile = {
        "driver": "GTiff",
        "height": values.shape[0],
        "width": values.shape[1],
        "count": 1,
        "dtype": values.dtype.name,
        "crs": crs,
        "transform": transform,
        "nodata": nodata,
    }
    with rasterio.open(path, "w", **profile) as dst:
        dst.write(values, 1)


@pytest.fixture
def aligned_bands(tmp_path: Path) -> dict[str, Path]:
    base = np.arange(1, 101, dtype=np.uint16).reshape(10, 10)
    paths = {
        "blue": tmp_path / "B2.tif",
        "green": tmp_path / "B3.tif",
        "red": tmp_path / "B4.tif",
        "nir": tmp_path / "B5.tif",
    }
    for offset, name in enumerate(("blue", "green", "red", "nir")):
        _write_band(paths[name], base + offset * 10)
    return paths


def test_create_composites_writes_png_and_geotiff(
    tmp_path: Path,
    aligned_bands: dict[str, Path],
) -> None:
    output_dir = tmp_path / "outputs"
    outputs = create_composites(
        aligned_bands,
        output_dir=output_dir,
        prefix="test_scene",
        percentiles=(2, 98),
    )

    assert set(outputs) == {
        "true_color_png",
        "false_color_png",
        "true_color_geotiff",
        "false_color_geotiff",
    }
    assert all(path.is_file() for path in outputs.values())

    with Image.open(outputs["true_color_png"]) as image:
        assert image.mode == "RGBA"
        assert image.size == (10, 10)

    with rasterio.open(outputs["false_color_geotiff"]) as src:
        assert src.count == 4
        assert src.width == 10
        assert src.height == 10
        assert src.crs.to_string() == "EPSG:32639"
        assert src.descriptions == ("NIR (B5)", "Red (B4)", "Green (B3)", "Alpha")


def test_misaligned_bands_are_rejected(tmp_path: Path) -> None:
    paths = {
        "blue": tmp_path / "B2.tif",
        "green": tmp_path / "B3.tif",
        "red": tmp_path / "B4.tif",
        "nir": tmp_path / "B5.tif",
    }
    values = np.arange(1, 101, dtype=np.uint16).reshape(10, 10)
    for name in ("blue", "green", "red"):
        _write_band(paths[name], values)

    _write_band(
        paths["nir"],
        values,
        transform=from_origin(500030, 4000000, 30, 30),
    )

    with pytest.raises(ValueError, match="Transform mismatch"):
        create_composites(paths, output_dir=tmp_path / "outputs")


def test_missing_input_is_reported(
    tmp_path: Path,
    aligned_bands: dict[str, Path],
) -> None:
    aligned_bands["nir"] = tmp_path / "missing_B5.tif"

    with pytest.raises(FileNotFoundError, match="NIR band file not found"):
        create_composites(aligned_bands, output_dir=tmp_path / "outputs")


def test_no_valid_overlap_is_rejected(tmp_path: Path) -> None:
    paths = {
        "blue": tmp_path / "B2.tif",
        "green": tmp_path / "B3.tif",
        "red": tmp_path / "B4.tif",
        "nir": tmp_path / "B5.tif",
    }
    values = np.zeros((5, 5), dtype=np.uint16)
    for name in paths:
        _write_band(paths[name], values)

    with pytest.raises(ValueError, match="no overlapping valid pixels"):
        create_composites(paths, output_dir=tmp_path / "outputs")
