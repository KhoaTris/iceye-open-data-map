# Finding the right image in ICEYE's open radar archive

![The page with a radar image of Tenerife placed on the map](docs/images/page.png)

ICEYE gives away hundreds of radar images, but its catalogue is a long list of files named like
`ICEYE_ETH0SK_20260224T021333Z_8969467_X53_SM`. This web page makes the archive searchable: by place, date,
mode, satellite and angle. A click lays the radar image in its true position on the map.

It also answers a question that the catalogue does not: **which images show the same place from the same
direction, and are their orbits close enough for interferometry?**

*Unofficial. I have no connection with ICEYE.*

## What is in the archive

On 24 December 2026: 728 images, 6.2 TB, from 35 satellites, in or near 147 countries and territories.

- **687 images come with complex data** (SLC), which holds the phase and is needed for interferometry.
- **Only 18 views were taken more than once.** Ten of them have pairs that fit for interferometry by their
  geometry.
- **171 of the 183 pairs are from one place:** Teide on Tenerife, imaged on 19 days in a row. The next best is
  Réunion with 4. Whoever wants to learn interferometry with ICEYE data should start there.

I used the Teide series in another project, `iceye-daily-coherence`.

## Run it

The page is plain HTML and JavaScript in [`docs/`](docs), without a server or a build step. GitHub Pages can
serve it as it is. On your own computer (Python 3.10 or newer):

```
pip install -e ".[dev]"
openmap serve
```

Then open http://localhost:8000. To add images that ICEYE has published since:

```
openmap update
pytest
```

Only new images are read, so an update takes seconds.

## How it works

1. **Catalogue:** [`catalogue.py`](src/openmap/catalogue.py) reads every entry (STAC format), keeps about 500
   bytes of it and asks for the size of each file, because the largest has 50 GB.
2. **Place:** [`places.py`](src/openmap/places.py) finds the country, or the nearest one for images at sea.
3. **Same view:** [`repeats.py`](src/openmap/repeats.py) groups images with the same mode, flight and look
   direction, less than 5 km apart and within half a degree of angle.
4. **Orbit distance:** for each group it reads the precise orbits and measures how far apart the satellites
   were, at right angles to the line of sight. A pair counts as fitting when this is below half of the
   distance at which the phase is lost completely, and when the images are from different passes.
5. **Page:** [`app.js`](docs/app.js) filters the index in the browser. Radar images are not north-up, so a
   small map layer turns and stretches each preview onto its four corners.

## Known limits

- "Fits" is about geometry only. Forest or water can still lose the phase within a day, and two different
  satellites may differ in more than their orbit.
- The previews are laid on the map with four corner points. In mountains they can be off by some hundred metres.
- Places at sea carry the name of the nearest country. That is not a statement about borders.

## Data and credits

- Images and catalogue: ICEYE Open Data, CC BY 4.0
  ([catalogue](https://iceye-open-data-catalog.s3.us-west-2.amazonaws.com/catalog.json)).
- Land and countries: [Natural Earth](https://www.naturalearthdata.com), public domain. Street map: ©
  [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors.
- Map library: [Leaflet](https://leafletjs.com), BSD 2-Clause, copy in [`docs/vendor`](docs/vendor/leaflet).

The code was written with the help of an AI coding assistant. MIT licence.
