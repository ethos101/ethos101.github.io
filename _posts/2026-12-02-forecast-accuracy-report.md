---
title: Forecast Accuracy Report
date: 2026-12-02
categories: [forecast]
description: "A plain-language look at how accurate the stargazing forecast has been, with cloud-cover error, green-night accuracy, and GO call results."
excerpt: "A plain-language look at how accurate the stargazing forecast has been, with cloud-cover error, green-night accuracy, and GO call results."
header:
  teaser: /images/forecast-accuracy.svg
---

<div class="accuracy-report">
<h1>Forecast accuracy</h1>

<p><strong>What this page shows:</strong> how close the stargazing forecast came to the weather that actually happened. Each forecast is compared with archived observations for the same night.</p>

<ul class="accuracy-report__stats">
  <li><strong>52</strong> forecasts checked over <strong>11</strong> nights</li>
  <li><strong>17.1%</strong> average cloud-cover error</li>
  <li><strong>81%</strong> of forecasts correctly called whether a night would be green</li>
  <li><strong>15 of 15</strong> GO forecasts were actually green</li>
</ul>

<p class="small"><strong>What “green” means:</strong> from 6–11 PM, weighted cloud cover is 30% or less, wind is under 10 mph, and gusts are under 20 mph.</p>

<p class="muted">Updated {{ site.time | date: '%B %-d, %Y at %-I:%M %p' }}.</p>

<h2>Skill by lead time</h2>
<p class="small">How cloud-cover error changes when the forecast looks further ahead. “Lead” is the number of days before the night.</p>
<div class="card"><svg viewBox="0 0 720 240" width="100%" role="img" aria-label="Average cloud-cover error by days ahead"><line x1="36" y1="204" x2="684" y2="204" stroke="#3a4a85"/><text x="36" y="20" fill="#9fb0e6" font-size="13">Average cloud-cover error (%) by days ahead</text><rect x="54.5" y="144.5" width="55.5" height="59.5" rx="4" fill="#3fa7f5"/><text x="82.3" y="138.5" fill="#e8ecff" font-size="13" text-anchor="middle">12</text><text x="82.3" y="224.0" fill="#9fb0e6" font-size="13" text-anchor="middle">0d</text><rect x="147.1" y="155.5" width="55.5" height="48.5" rx="4" fill="#3fa7f5"/><text x="174.9" y="149.5" fill="#e8ecff" font-size="13" text-anchor="middle">10</text><text x="174.9" y="224.0" fill="#9fb0e6" font-size="13" text-anchor="middle">1d</text><rect x="239.7" y="102.0" width="55.5" height="102.0" rx="4" fill="#3fa7f5"/><text x="267.4" y="96.0" fill="#e8ecff" font-size="13" text-anchor="middle">20</text><text x="267.4" y="224.0" fill="#9fb0e6" font-size="13" text-anchor="middle">2d</text><rect x="332.2" y="123.0" width="55.5" height="81.0" rx="4" fill="#3fa7f5"/><text x="360.0" y="117.0" fill="#e8ecff" font-size="13" text-anchor="middle">16</text><text x="360.0" y="224.0" fill="#9fb0e6" font-size="13" text-anchor="middle">3d</text><rect x="424.8" y="100.0" width="55.5" height="104.0" rx="4" fill="#3fa7f5"/><text x="452.6" y="94.0" fill="#e8ecff" font-size="13" text-anchor="middle">21</text><text x="452.6" y="224.0" fill="#9fb0e6" font-size="13" text-anchor="middle">4d</text><rect x="517.4" y="36.0" width="55.5" height="168.0" rx="4" fill="#3fa7f5"/><text x="545.1" y="30.0" fill="#e8ecff" font-size="13" text-anchor="middle">34</text><text x="545.1" y="224.0" fill="#9fb0e6" font-size="13" text-anchor="middle">5d</text><rect x="609.9" y="196.5" width="55.5" height="7.5" rx="4" fill="#3fa7f5"/><text x="637.7" y="190.5" fill="#e8ecff" font-size="13" text-anchor="middle">2</text><text x="637.7" y="224.0" fill="#9fb0e6" font-size="13" text-anchor="middle">6d</text></svg></div>
<table><tr><th>Days ahead</th><th>Forecasts</th><th>Avg. cloud error</th><th>Green call correct</th></tr>
<tr><td>0 days</td><td>11</td><td>11.9%</td><td>91%</td></tr><tr><td>1 day</td><td>10</td><td>9.7%</td><td>90%</td></tr><tr><td>2 days</td><td>9</td><td>20.4%</td><td>89%</td></tr><tr><td>3 days</td><td>8</td><td>16.2%</td><td>88%</td></tr><tr><td>4 days</td><td>7</td><td>20.8%</td><td>57%</td></tr><tr><td>5 days</td><td>6</td><td>33.6%</td><td>50%</td></tr><tr><td>6 days</td><td>1</td><td>1.5%</td><td>100%</td></tr>
</table>
<h2>Recent nights</h2>
<p class="small">The latest verified nights. Forecast values use the shortest available lead time; actual values come from archived weather data.</p>
<div class="card"><table style="width:100%"><tr><th style="min-width:3.5em">Night</th><th style="min-width:1.5em">Lead</th><th style="min-width:4.5em">Forecast (cloud/wind/gust)</th><th style="min-width:8em">Actual</th><th>Green?</th><th>GO call</th><th style="min-width:2em">Cloud error</th></tr>
<tr><td>2026-11-27</td><td>0</td><td>53% / 6 / 16</td><td>22% / 8 / 13</td><td>❌</td><td>MAYBE</td><td>-30</td></tr><tr><td>2026-11-26</td><td>0</td><td>0% / 6 / 11</td><td>0% / 6 / 10</td><td>✅</td><td>GO</td><td>+0</td></tr><tr><td>2026-11-25</td><td>0</td><td>0% / 6 / 13</td><td>0% / 7 / 12</td><td>✅</td><td>GO</td><td>-0</td></tr><tr><td>2026-11-24</td><td>0</td><td>92% / 4 / 14</td><td>52% / 7 / 12</td><td>✅</td><td>NO</td><td>-40</td></tr><tr><td>2026-11-23</td><td>0</td><td>2% / 5 / 12</td><td>3% / 6 / 11</td><td>✅</td><td>GO</td><td>+1</td></tr><tr><td>2026-11-22</td><td>0</td><td>100% / 20 / 36</td><td>91% / 15 / 31</td><td>✅</td><td>NO</td><td>-9</td></tr><tr><td>2026-11-21</td><td>0</td><td>99% / 9 / 18</td><td>99% / 8 / 15</td><td>✅</td><td>NO</td><td>+0</td></tr><tr><td>2026-11-20</td><td>0</td><td>88% / 8 / 17</td><td>80% / 14 / 27</td><td>✅</td><td>NO</td><td>-8</td></tr><tr><td>2026-11-19</td><td>0</td><td>82% / 8 / 17</td><td>73% / 7 / 14</td><td>✅</td><td>NO</td><td>-8</td></tr><tr><td>2026-11-18</td><td>0</td><td>51% / 14 / 26</td><td>18% / 14 / 27</td><td>✅</td><td>MAYBE</td><td>-33</td></tr><tr><td>2026-11-17</td><td>0</td><td>100% / 12 / 28</td><td>100% / 11 / 21</td><td>✅</td><td>NO</td><td>+0</td></tr>
</table></div>
</div>
