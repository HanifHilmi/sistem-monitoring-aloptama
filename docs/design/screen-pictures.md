# SIMOLA design: pictures of the systems' own web pages

**Status:** approved by the Product Owner on 2026-12-29, as drawn and with S1–S8, and built the same day (PRD v2.29,
FR-PIC-001 to 003, D:PIC). On staging and production since the same day (44629a4).
**Source:** the Product Owner's request of 2026-12-29, quoted in §1. Facts in §2 come from read-only requests to the
web pages the same day. Internal addresses are left out: this repository is public.

## 1. What was asked

- Real screenshots of what the AWOS and AWS Digi show, not pictures drawn by SIMOLA.
- **Nothing installed** on the AWOS, and no script on the client PC. SIMOLA doesn't use RustDesk.
- After seeing that the full three-column screen can't be had that way: "we use the web screenshot only then".
- "no daily pdf, only save 1 screenshot perday at 00.00 UTC but the "System" page on SIMOLA keep it updated every 5
  minutes(1 temporary save only)".

## 2. What was found (2026-12-29)

| | AWOS WIDN | AWOS Tambelan | AWS Digi |
|---|---|---|---|
| Page | the AWOS's own live page | the same page | its TV display, `/display/tv1` |
| Sign-in | none | none | none |
| Tried | yes, a real picture taken | yes, a real picture drawn from the page's own parts | yes, a real picture taken |
| Shows | 2-minute wind, gust, visibility, weather, sky, temperature, dew point, QNH, density altitude, METAR | see below | temperature, dew point, humidity, rain and evaporation of 24 hours, pressure, QFE, QFF, QNH, wind, solar radiation |

- **One position only.** The live page doesn't have the desktop screen's three columns, nor QFE, QFF, solar radiation,
  rain totals or lightning.
- **Tambelan's live page leaves out temperature, dew point and QNH.** They show as `///` although the AWOS has them.
  It's a mistake in the page's script: without a cloud sensor it skips the values that follow. The AWOS's
  **plain-text page** has them all, plus humidity.
- **WIDN's CDP2 showed an old SPECI** (28 December 21:37 UTC) where CDP1 showed the latest METAR.
- **AWS Digi has two TV displays without a sign-in** (pointed out by the Product Owner): `tv1`, a modern layout, and
  `tv2`, an older one with the same values. The full dashboard (`/display/main`) does need a sign-in; it adds the 1-
  and 10-minute winds, the temperature extremes, rain per 1, 3 and 6 hours, sunshine, the pan's values and the METAR.
- `tv1` at 05:26 UTC equalled the minute SIMOLA stored: 28.8 °C, dew point 24.6, 1011.3, QFE 1011.5, QFF 1013.7,
  QNH 1013.9 hPa, 276.0 W/m².
- The AWOS's page only asks for data (GET); it sends and changes nothing. It consists of five files. AWS Digi's page
  loads its files the same way, then receives its values over a live connection (`/ws/public`) without sending
  anything itself.
- One round of all three pictures took 4 seconds, 2 seconds of processor time and 390 MB of memory. As JPEG they are
  96 KB (WIDN), 40 KB (Tambelan) and 156 KB (AWS Digi).

## 3. Proposal

| # | Topic | Proposal |
|---|---|---|
| S1 | Which pages | WIDN: the live page. Tambelan: the **plain-text page**, because its live page is incomplete. AWS Digi: `tv1` |
| S2 | Latest picture | A new one **every 5 minutes** for each system, on its System page. It replaces the one before: only one is kept |
| S3 | Saved picture | **One a day at 00:00 UTC**, kept. If a page doesn't answer then, the first good picture until 01:00 UTC counts, with its own time. After that the day has none; an old picture is never used instead |
| S4 | Which CDP | CDP1. If it doesn't answer, CDP2, and the caption says so |
| S5 | No answer, old data | The latest picture stays, dimmed, with "no answer, last picture" and its time. The same mark appears when the time on the page is more than 5 minutes behind ours; such a picture isn't saved for the day |
| S6 | Unchanged | The picture is kept exactly as the page shows it. System, CDP and time stand in a caption beside it, never drawn over it. The caption on the card also names a sensor with an open fault mark [D:MARK], the large view doesn't (Product Owner, 2026-12-29, after seeing it on production): AWS Digi's page shows an evaporation of 0.0 while the pan's level sensor is broken |
| S7 | Where | At the top of the System page's right column (below the grid on a phone). A click opens it large, with the saved days of the chosen month under it and a download. **Behind the login only**, because the pages show the METAR [D:RPT] |
| S8 | No account | SIMOLA signs in nowhere for the pictures. AWS Digi's account keeps its three calls [D:DIGI-D4]; its full dashboard is left out |

## 4. How it works

1. **A new small service draws the pages** in a browser and saves the picture. It starts a browser only for a picture
   and stops it afterwards; one at a time.
2. **The browser has no network of its own.** Everything a page asks for goes through a filter in SIMOLA, which lets
   only the reading of the listed pages through: their files with GET, and AWS Digi's public live values. Sign-in
   pages, settings and any other address are refused. The filter uses the connections SIMOLA already has: the station
   LAN for WIDN and AWS Digi, SIMOLA's own Tailscale for Tambelan.
3. **The worker stores** the picture with its system, CDP, the page's time and ours. The browser runs on WIB,
   so AWS Digi's left clock is right.
4. **The two talk over a socket file** in a folder they share. The service's container has no network at all, and it
   gets no password or key (PRD v2.45); as a second safeguard it drops everything but its own settings before it opens
   a page (Coolify gives every container all variables).
5. **The page's own time** comes from what the page was given: the AWOS's value file, the text page's update time, and
   for AWS Digi its server's clock, but never later than its values are valid, so a stopped logger shows as old.
6. **At midnight** the AWOS's page is about a minute behind and still shows 23:59. SIMOLA tries again every minute until
   the page shows the new day, so the day's picture is usually taken at 00:01.
7. **When the drawing itself fails** the system isn't blamed: the card says that the picture hasn't been renewed.

Nothing changes on the AWOS, and SIMOLA stays read-only towards it (NFR-SEC-009). The saved pictures are about 110 MB a
year; the latest ones never more than 0.3 MB. Staging takes a picture once an hour instead of every 5 minutes, so the
pages aren't asked twice as often.

## 5. Checks before it is done

- A picture equals the page: its values are compared with the minute SIMOLA stored for that time.
- No answer, a late answer, an old page and a missing CDP1 each give the result in S3 to S5.
- After an hour there is still one latest picture per system, and after two days two saved ones.
- The filter refuses every address, page and method that isn't listed. A visitor without a login gets
  no picture.
- Memory on the server while a picture is drawn, on staging first.
