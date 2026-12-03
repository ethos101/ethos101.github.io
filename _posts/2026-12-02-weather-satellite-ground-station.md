---
title: "Listening to the Weather: My Old Satellite Ground Station"
date: 2026-12-02
categories: [weather]
description: "A look back at the homebrew NOAA weather satellite station that captured live images of North America from 137 MHz, and the archive site it produced."
excerpt: "Before the observatory, there was a simpler kind of skywatching: listening. A look back at the homebrew NOAA weather satellite station and its archive site."
header:
  teaser: /images/weather/noaa-15-2025-06-23-msa.jpg
---

Before I was pointing telescopes at the night sky, I spent a stretch of 2025 pointing an antenna at the daytime sky. For a few months I ran a small weather satellite ground station from home in Minneapolis, capturing live images from the NOAA polar-orbiting satellites as they passed overhead.

The whole operation is preserved on an old site of mine, frozen at the last pass in June 2025:

[Weather Satellite Images for Minneapolis, USA](https://s3.us-east-1.amazonaws.com/fnweather.com/index.html)

Fair warning: the pass schedule on that page expired a long time ago. The images, though, are still there.

## The setup

It was about as simple as satellite reception gets:

- **Satellites:** NOAA-15, NOAA-18, and NOAA-19, broadcasting Automatic Picture Transmission (APT) imagery at 137 MHz
- **Antenna:** a 3-element yagi pointed straight up, mounted on the roof
- **Receiver:** a Nooelec NESDR SMArTee v2 software-defined radio with a SAWbird+ NOAA low-noise amplifier and filter

![A three-element yagi antenna mounted above the roofline against a clear blue sky](/images/weather/yagi-antenna.jpg)

No rotator, no tracking. The antenna just stared at the zenith and waited. That worked because the satellites are in low polar orbits and pass nearly overhead a few times a day, but it also meant the fixed beam favored high passes. Low passes were hit or miss — sometimes noisy, sometimes surprisingly clean.

Each pass lasted around 15 minutes. I recorded the audio from the SDR, fed it to WXtoImg, and let it decode the APT signal line by line into an image. WXtoImg also handled the map overlays, the false-color enhancements, and the HTML that became the website. I mostly just tried to be home when the good passes came through.

## The images

The captures below use WXtoImg's Multi-Spectral Analysis enhancement, which blends the visible channel with the thermal infrared channel. Land shows up in greens and browns, water goes deep blue, and clouds run from bright white (cold, high tops) to gray (warmer, lower cloud). State borders and coastlines are overlaid in yellow.

The best pass of the bunch, on the morning of June 23, 2025 — southbound at 79° elevation:

![NOAA-15 weather satellite image of the Upper Midwest and Great Lakes under a broad cloud shield](/images/weather/noaa-15-2025-06-23-msa.jpg)

A morning pass the next day, looking west across the Rockies and the Pacific coast:

![NOAA-15 weather satellite image of the western United States and Pacific coast](/images/weather/noaa-15-2025-06-24-msa.jpg)

June 11, 2025, an 81° pass with a long frontal cloud band draped from Texas up through the Plains:

![NOAA-15 weather satellite image of the central United States with a frontal cloud band](/images/weather/noaa-15-2025-06-11-msa.jpg)

And an evening pass on June 5, 2025 — the 88° pass, nearly straight overhead, with the Great Lakes and the East Coast in late-day light:

![NOAA-15 weather satellite image of the Great Lakes and eastern United States in evening light](/images/weather/noaa-15-2025-06-05-msa.jpg)

## What the old site did

The page was generated automatically after every pass. Alongside each image it recorded the satellite, direction (northbound or southbound), maximum elevation, frequency, enhancement, and projection, plus a table of the next scheduled passes over Minneapolis in Central Daylight Time. It was a nice little loop: antenna up, pass comes through, image appears, schedule updates.

Looking at it now, what I like most is how unpolished it is. Black background, plain HTML tables, images that are a little skewed at the edges where the satellite was low or the signal dropped out. It's an honest record of a hobby running in the background of the day.

The station is long since packed away, and those old satellites are getting on in years. But the archive is still up, and the pictures still hold up.
