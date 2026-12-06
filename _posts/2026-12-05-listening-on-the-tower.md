---
title: "Listening on the Tower: A Dual-Band WebSDR"
date: 2026-12-05
categories: [radio]
description: "Notes on the new receive-only WebSDR at Willow Creek Observatory: a dual-band base station antenna on the 50-foot tower and a Nooelec NESDR SMArT."
excerpt: "The observatory has a WebSDR now — a receive-only window on the local 2-meter and 70-centimeter bands, fed from the top of the 50-foot tower."
header:
  teaser: /images/websdr-tower.webp
---

The observatory has a WebSDR of its own:

[**sdr.willowcreekobservatory.com**](https://sdr.willowcreekobservatory.com/){: target="_blank" rel="noopener noreferrer"}

It is receive-only and open to anyone with a browser. No software to install, no account, no schedule.

![Illustration of the tower at night, topped with a dual-band vertical antenna, with the observatory dome below](/images/websdr-tower.webp)

## The antenna

The antenna is a dual-band base station vertical for 2 meters and 70 centimeters, mounted at the top of the 50-foot tower. Height matters more than gain for local work: the tower gets it clear of the roofline and the pines, and the low takeoff angle helps with weaker signals farther out.

A run of coax brings the signal down the tower to the shack. It is not long as feedlines go, so loss stays manageable, and the extra height does more for the station than a few more decibels of antenna gain would.

## The receiver

The radio is a Nooelec NESDR SMArT, an inexpensive RTL-SDR with a temperature-compensated oscillator and a tuning range of roughly 24 MHz to 1.7 GHz. The 2-meter and 70-centimeter bands sit comfortably inside that range.

The SDR is receive-only, so the station never transmits. That keeps the setup simple: one antenna, one receiver, and a small always-on server sharing the audio and waterfall with the web.

## Listening

Open the site, pick a band, and click anywhere on the waterfall to tune. Activity is mostly local — repeater chatter, simplex contacts, the occasional signal from farther away when the band opens up. On 70 centimeters the traffic is sparser, but the waterfall makes it easy to see what is there.

One thing to know: it is a single receiver. If another listener moves the dial, everyone moves with it. That is part of the charm of a shared radio.

The station stays on the air as long as power and the network do. Ice, wind, and the occasional Minnesota thunderstorm are the usual reasons it does not.

The weather satellite station listened on a schedule. This one just listens. Tune in.
