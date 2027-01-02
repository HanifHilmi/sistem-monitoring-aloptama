# SIMOLA design: network page

**Status:** approved by the Product Owner on 2026-12-28, as drawn and with N1–N11, and built the same day (PRD v2.27,
FR-NET-001 to 004, D:NET). On staging and production since 2026-12-28. The intranet server was named on 2026-12-30
(N12, PRD v2.33) and is checked on production since then; Q2 and Q3 in §6 are still open.
**Source:** the Product Owner's request of 2026-12-28, quoted in §1. Facts in §2 come from read-only checks and one
small speed measurement per line on the same day. Internal addresses are left out: this repository is public.

A new page shows whether the station's three networks work: **Jaringan Internet**, **Jaringan Intranet** and
**Jaringan AFTN**, now and over time.

---

## 1. What was asked

- One page for the internet, the intranet and AFTN.
- The server is connected to the station's WLAN and LAN. The station uses Indibiz (ordinary internet) beside Astinet
  (for the BMKG intranet).
- Every minute: is the connection fine?
- Every 30 minutes: a speed test to the internet over the WLAN and over the LAN. None on the intranet.
- AFTN is followed only through what the AWOS gives us.

## 2. What was found (2026-12-28)

**The server has two separate ways out.**

| | LAN (cable) | WLAN (Wi-Fi) |
|---|---|---|
| Own router, own public address | yes | yes, a different one |
| Used today for | everything: the public site, the AWOS files, Tailscale | nothing, unless the LAN is unplugged |
| Delay to the internet (5 pings) | 4–5 ms | 7–190 ms, uneven |
| Speed, one small test, 15:00 WIB | 14.8 Mbps down, 19.2 up | 16.1 Mbps down, 11.6 up |

- The LAN line itself reaches the internet too, so both lines can be tested to the internet as asked.
- **The LAN leaves through one line only, and it is not the Indibiz one** (checked further on 2026-12-28, because the
  Product Owner wasn't sure whether the LAN combines both):
  - Every test over the LAN came out of the same public address: 18 web requests to 6 services, 4 without encryption
    and 3 of another kind (UDP). 13 well-known sites all go the same way, bmkg.go.id included. The WLAN has another
    address in every test.
  - The WLAN's address is registered as Telkom's broadband service, and its largest packet is 1492 bytes, as on a
    line that signs in like home internet. The LAN has neither: full 1500-byte packets, and a public network right
    behind the station's router, as on a dedicated line.
  - So the LAN is consistent with Astinet alone. **What can't be seen from the server:** whether the router keeps
    Indibiz as a spare for when Astinet fails, or sends other computers or the intranet another way. The router's
    settings or its manager can tell, and N11 makes the page notice it.
  - Name lookups over the LAN are answered by Telkom's own name servers, whichever server is asked. So a lookup that
    works doesn't prove much, and never decides the status alone.
- Over the LAN the server also reaches the AWOS network, one step away. That proves only the station's own network,
  not the BMKG intranet. **Which intranet server should answer is not known yet** (Q1).

**AFTN: the AWOS alarm alone would mislead.**

- The alarm for a failed AFTN connection was last raised on 8 October 2026 and was never ended by the AWOS. Messages
  kept going out: the next one a minute later, and 3,568 in the last 30 days.
- From 2 to 5 November 2026 no message went out for 81.5 hours, and the AWOS raised no alarm (`aftn.md` §1).
- That is the only time since 1 January 2026 with more than 65 minutes between two messages. Half-hourly reports make
  the messages themselves a good signal.

**How SIMOLA can test each line.** SIMOLA's containers always leave through the LAN, so none of them can test the
WLAN. A program on the server's own network can choose the line for each connection without special rights; this was
tried on both lines. Coolify's source shows that it accepts such a container; staging has to prove it.

## 3. Decisions (D:NET)

| # | Question | Decision |
|---|---|---|
| N1 | What each network means | **Internet:** two lines, WLAN (Indibiz) and LAN (Astinet), tested and shown separately. **Intranet:** over the LAN to one or two BMKG servers the Product Owner names. **AFTN:** the AWOS's files only |
| N2 | The check of every minute | For each line: do three well-known internet servers answer, does looking up a name work, and how long does opening a connection take. The line is **up** when at least one server answers. When none answers, the check is repeated within the same minute before it counts as **down**, and only then is the line's own router asked. If the router answers but the internet doesn't, the page says the fault is at the provider; if the router doesn't, at the cable, Wi-Fi or router |
| N3 | The speed test | At minutes 10 and 40 (LAN) and 11 and 41 (WLAN), away from the full and half hours when reports go out; never both at once. Down, then up, at most 10 seconds and 25 MB down and 10 MB up. So at most about **1.7 GB a day and 50 GB a month per line** |
| N4 | Which speed test service | **Cloudflare's.** It already carries SIMOLA's public site, so nobody new learns our address. M-Lab publishes the address of whoever tests. Ookla's terms for automatic use could not be confirmed |
| N5 | AFTN's status | From the messages: **going out**, with the time of the last one, or **not going out**, by the rule that exists (two issued reports in a row not sent, FR-DSH-010). The AWOS alarm is shown beside it but never decides. AFTN can't be known every minute, only when a report was due |
| N6 | Who sees the page | **Signed-in users only**, as with AFTN today. Weak spots of the station's network are not for the public |
| N7 | Problems panel, signed-in only | LAN down for 3 minutes, or two intranet checks in a row (N12): Critical. WLAN down for 5 minutes: Major. AFTN keeps its present items. A slow line is shown on the page but raises nothing until there are a few weeks of measurements to set a limit from |
| N8 | SLA and OLA | **Not touched.** The page has its own figures: how much of the time each line was up |
| N9 | Staging | Checks every minute like production, but its speed test is off after the trial, so the lines aren't tested twice |
| N10 | History | Every minute and every speed test is kept |
| N11 | Which line the LAN really uses | **The page notices a change.** With each check SIMOLA compares the LAN's public address with the one before and with the WLAN's. If the LAN leaves through another line, the page says so and since when; the internet still counts as up. The address itself is not shown |
| N12 | The intranet server (2026-12-30) | **One server, one address, every 5 minutes, from production only.** The Product Owner named it and allowed that single address; the rest of its range stays off limits. A check stands for its 5 minutes, and two failed checks in a row are a problem. Staging has no intranet server and says so |

**The page.** Three parts, one per network, each with its state now, since when, and the share of time up; a strip of
the day's minutes per line; the delay; and the speed tests of the period as a chart per line. No plain tables
(UX-013). A minute without a check, because the server or SIMOLA was off, shows as *not measured*, never as down.

## 4. How it is built

- **One more small container in SIMOLA**, deployed through Coolify with the rest. It works on the server's own network
  instead of a Docker network, so no new network or route is made. Code: `backend/simola/netcheck.py` (the checks),
  `ingestion/net_files.py` (into the database), `network.py` (the page's figures and Problems).
- It has no special rights and no open port, and it doesn't use the database. It writes its results to a shared folder;
  SIMOLA's worker reads them into the database every 15 seconds.
- **Passwords:** Coolify gives every container of an application all of its variables, passwords included (found while
  building). So the checker starts itself again with only the few settings it needs, before it opens any connection.
  Since PRD v2.45 it isn't handed a password at all (`x-no-secrets` in `docker-compose.yml`); the restart stays as a
  second safeguard.
- **Off-limits addresses:** every connection it makes goes through one function that refuses the ranges in
  `SIMOLA_FORBIDDEN_NETS`. With an intranet server set but no such range, it doesn't start. `SIMOLA_NET_ALLOWED`
  names the single addresses inside such a range that the intranet check may reach (N12): no range and no name, and only
  on the port of that check.
- **Public addresses** are never written down or logged. A line's address becomes a fingerprint, made with a secret that
  stays in the shared folder. The fingerprint is enough to tell "the same as before" from "another one".
- **The price:** a container on the server's own network can reach everything the server can. The points above keep
  that small, but it is a change from today, where every container is on its own network.
- The lines' names and the intranet servers are settings in Coolify, not in the repository.

## 5. Limits

- When the LAN is down, the public address of SIMOLA doesn't work either, because the site goes out over it. The
  checks go on, and the page shows the interruption afterwards.
- A speed test fills the line for up to 20 seconds. It starts only after that minute's check has finished, so no check
  is measured during one.
- **The WLAN is slow to open a connection at busy hours** (measured while building, 2026-12-28; corrected 2026-12-29):
  a ping (7–24 ms) and a name lookup (5 ms) are quick and nothing is lost, but in the evening and in the morning
  opening a new connection to the internet took 0.6 to 2 seconds, against 4–5 ms over the LAN. In the night between it
  took 11–16 ms, so it is no fixed property of the line; the cause isn't known. The page's response time is
  exactly this figure, because it is what people notice when a page opens. The check waits 5 seconds for an answer, so
  this slowness never counts as an interruption.
- One server sees the lines from one place. If its cable or its Wi-Fi card fails, the line looks down although others
  may still work; the router check tells these apart.

## 6. Questions only the Product Owner can answer

- **Q1.** Answered on 2026-12-30: see N12.
- **Q2.** Does Indibiz or Astinet have a data limit or a fair-use rule that 50 GB a month would touch?
- **Q3.** Does the LAN's public address match the one in the Astinet contract? That would confirm §2. And does the
  station's router keep Indibiz as a spare for the LAN?
