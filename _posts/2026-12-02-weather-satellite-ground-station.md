---
title: "Listening to the Weather: My Old Satellite Ground Station"
date: 2026-12-02
categories: [weather]
description: "A look back at the homebrew NOAA weather satellite station I ran from Pine River, Minnesota, and the archive site it produced."
excerpt: "A short look back at the homebrew NOAA weather satellite station I ran from Pine River, Minnesota."
header:
  teaser: /images/weather/noaa-15-2025-06-23-msa.jpg
gallery: false
---

I first tried a weather satellite ground station from home in Issaquah, Washington, then started it up again after moving to Pine River, Minnesota. I had been imaging through telescopes before that; this was a detour into listening instead.

The old site is from that second round, frozen at the last pass in June 2025:

[Weather Satellite Images for Pine River, MN](https://s3.us-east-1.amazonaws.com/fnweather.com/index.html){: target="_blank" rel="noopener noreferrer"}

## The setup

- **Satellites:** NOAA-15, NOAA-18, and NOAA-19, sending APT imagery at 137 MHz
- **Antenna:** a 3-element yagi pointed straight up
- **Receiver:** a Nooelec NESDR SMArTee v2 with a SAWbird+ NOAA amplifier

![A three-element yagi antenna above the roofline against a clear blue sky](/images/weather/yagi-antenna.jpg)

No rotator, no tracking. The fixed antenna favored high passes; low ones were hit or miss.

Each pass lasted about 15 minutes. I recorded the audio, ran it through WXtoImg, and got an image with map overlays and false color. WXtoImg also generated the HTML for the site.

## The images

These use WXtoImg's Multi-Spectral Analysis enhancement, which blends visible and thermal infrared. Land is green and brown, water deep blue, clouds white to gray. Borders are yellow.

June 23, 2025 — the best pass, southbound at 79°:

![NOAA-15 weather satellite image of the Upper Midwest and Great Lakes under a broad cloud shield](/images/weather/noaa-15-2025-06-23-msa.jpg)

June 24 — a morning pass over the Rockies and Pacific coast:

![NOAA-15 weather satellite image of the western United States and Pacific coast](/images/weather/noaa-15-2025-06-24-msa.jpg)

June 11 — an 81° pass with a frontal cloud band from Texas through the Plains:

![NOAA-15 weather satellite image of the central United States with a frontal cloud band](/images/weather/noaa-15-2025-06-11-msa.jpg)

June 5 — the 88° pass, nearly overhead, with the Great Lakes and East Coast in evening light:

![NOAA-15 weather satellite image of the Great Lakes and eastern United States in evening light](/images/weather/noaa-15-2025-06-05-msa.jpg)

## The old site

The page rebuilt after every pass, listing satellite, direction, elevation, frequency, and enhancement, plus the next scheduled passes. Black background, plain HTML tables, edges a little skewed where the signal faded. A good record of a hobby running in the background.

The satellites had been deemed excess and were being shut down to save money, so I captured the last passes I could to preserve their legacy. The station is packed away now, but the archive still works.
