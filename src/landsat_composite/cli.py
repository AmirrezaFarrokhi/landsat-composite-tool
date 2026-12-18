"""Command-line interface for Landsat color composites."""

from __future__ import annotations

import argparse

from .compositing import create_composites


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="landsat-composite",
        description=(
            "Create true-color and false-color composites from aligned "
            "Landsat 8/9 B2, B3, B4, and B5 GeoTIFF files."
        ),
    )
    parser.add_argument("--blue", required=True, help="Path to Landsat B2 (Blue) GeoTIFF.")
    parser.add_argument("--green", required=True, help="Path to Landsat B3 (Green) GeoTIFF.")
    parser.add_argument("--red", required=True, help="Path to Landsat B4 (Red) GeoTIFF.")
    parser.add_argument("--nir", required=True, help="Path to Landsat B5 (Near Infrared) GeoTIFF.")
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="Directory for generated images (default: outputs).",
    )
    parser.add_argument(
        "--prefix",
        default="landsat",
        help="Output filename prefix (default: landsat).",
    )
    parser.add_argument(
        "--percentiles",
        type=float,
        nargs=2,
        metavar=("LOWER", "UPPER"),
        default=(2.0, 98.0),
        help="Lower and upper stretch percentiles (default: 2 98).",
    )
    parser.add_argument(
        "--gamma",
        type=float,
        default=1.0,
        help="Gamma correction; 1.0 disables gamma adjustment (default: 1.0).",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    try:
        outputs = create_composites(
            band_paths={
                "blue": args.blue,
                "green": args.green,
                "red": args.red,
                "nir": args.nir,
            },
            output_dir=args.output_dir,
            prefix=args.prefix,
            percentiles=tuple(args.percentiles),
            gamma=args.gamma,
        )
    except (FileNotFoundError, ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")

    print("Landsat composites created successfully:")
    for output_type, path in outputs.items():
        print(f"  {output_type}: {path}")


if __name__ == "__main__":
    main()
