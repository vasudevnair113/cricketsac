# Cricket ground overlays

Open `index.html` for a visual gallery. Use `manifest.json` or `manifest.csv` to look up an image by the exact `ground` string in `../cricket_data.csv`.

## Contents

- `png/`: 28 Wikimedia-rendered PNG diagrams, 960 pixels wide, preserving source aspect ratio and transparency where supplied.
- `svg/`: 10 original SVGs downloaded before Wikimedia restricted original-file downloads. The manifest links to the original source for every diagram; an empty `svg` field means no local SVG is included.
- `metadata/`: original Wikimedia image metadata, including author, description, license and source URLs.
- `manifest.csv` / `manifest.json`: all 103 dataset ground names, availability, local paths and attribution.
- `missing_grounds.csv`: dataset grounds without an included diagram, ordered by number of deliveries.
- `search_results.json`: results of the broad Wikimedia searches used to find ground diagrams.
- `download_overlays.py`: repeatable downloader and gallery/manifest builder. Existing files and metadata are reused; standard PNG thumbnails are preferred to downloading originals.

## Coverage and style

28 distinct stadium diagrams cover 29 of the dataset's 103 ground names. Both Rose Bowl names use the same image. MCG, SCG and WACA abbreviations are mapped to their full stadium names. Arun Jaitley Stadium maps to the diagram under its former name, Feroz Shah Kotla.

26 diagrams are by XrysD, the artist of the supplied Lord's example, and use the same green field / gray stands style. Pallekele (Price Zero) and Vidarbha Cricket Association Stadium (AshwiniKalantri) are alternate Wikimedia diagrams, explicitly marked in the manifest and gallery.

The other 74 dataset names are marked `no_matching_diagram_found`. This means no suitable diagram was identified in this collection's search, not that none exists anywhere. No invented stadium outlines or generic ovals have been substituted. The counts refer to dataset names, not deduplicated physical venues.

## Attribution

XrysD's diagrams are licensed under **CC BY-SA 4.0**: https://creativecommons.org/licenses/by-sa/4.0/

Pallekele is dedicated under **CC0**; the VCA diagram is released into the **public domain** by its author. See each manifest entry and its source page for the applicable terms. Keep the author, source and license with reused images. No visual edits were made: PNGs are Wikimedia-rendered previews, and retained SVGs are originals.

Reference: https://commons.wikimedia.org/wiki/File:LordsCricketGroundPitchDimensions.svg

`cricket_engine/ground_geometry.py` locates the illustrated pitch and traces 360 boundary radii from the lower batting crease, using the connected playing surface and visible boundary line. The image keeps its original aspect ratio. The batter is labeled at the batting crease and field labels are white.

For image-backed grounds, the optimizer maps the learned radial grid proportionally to the traced boundary, limits fielder candidates to that shape, and recomputes coverage there. Probability shading terminates at that same boundary. The boundary scale sets the mean traced radius in CSV units; it does not convert the source data to metres. The lower end of the vertical illustrated pitch is the batting end, with the keeper behind it. Traces are derived from historical illustrations, not surveyed/current match boundary coordinates. Pixel tracing and the original diagrams may contain approximation errors. The dataset and trained model are unchanged.
