# SIMOLA design: the AWOS network, checked from inside

**Status:** approved to build by the Product Owner on 2027-01-02, after the trial by hand (§2), with the drawings and the
split in A11 and A12; requirements in PRD v2.43 (FR-NET-005 to FR-NET-007, [D:AWOSNET]). Staging, production, the key and
the installation on the PC each need their own yes. The drawings still show 11 devices, with the central hub (§2).
**Source:** the Product Owner may install software on the technicians' PC at Stamet and asked what it can do for the
AWOS monitoring. They chose this check as the first step. Addresses, equipment names and the PC's own details are left
out: this repository is public. Drawings: `docs/design/awos-net-mockups/` (private, never committed).

## 1. Why

SIMOLA reads the files of both CDPs and sees nothing else of the AWOS network. When a camera or a radio link fails,
nobody is told. When SIMOLA can't reach a CDP, it can't tell whether the CDP is off or only the way to it is broken: on
13 December 2026 both CDPs ran normally while SIMOLA read nothing for hours, because of a route on its own server.

The technicians' PC stands inside that network and is never switched off.

## 2. What was found

- **The PC:** a current Windows, with room to spare. It is on the AWOS network by cable and on the office Wi-Fi at the
  same time.
- **The drawing of AWOS CAT.III has 11 devices with an address in that network**, besides the PC: both CDPs, three radio
  links, two cameras, the central hub and three client PCs. Ten of them stood in the PC's own list of neighbours on
  29 December 2026. The central hub didn't.
- **A trial by hand on 2 January 2027** (§5, step 1), of which seven minutes were seen: ten devices answered every time,
  both CDPs included, within 0 to 3 ms. **The central hub never answered**, neither a ping nor Windows's own question whether it is
  there (21 rounds), while everything behind it did. So it works, but it can't be checked: it has no address of its own, or
  another one than the drawing says.
- **The PC's clock is at least four minutes ahead** of SIMOLA's server, which follows internet time (same trial). So B6 is
  needed: results are stored by SIMOLA's clock, never by the PC's.
- **What has no address can't be checked:** the data radios that carry the sensors' data, the small hubs, the serial
  devices and the solar panels. The sensors' data itself goes on telling whether the data radios work.

## 3. Proposal

| # | Topic | Proposal |
|---|---|---|
| A1 | What is checked | The devices an Admin ticks in the topology, at their address there. So there is one list and one place for addresses. To begin with: the ten of §2 that answer, without the central hub |
| A2 | How | One ping a minute per device. Without an answer, two more within the same minute; then the PC asks whether the device is there at all (ARP), because some devices ignore pings. Only when that fails too has the device *not answered*. No sign-in, no file, no other port, on the CDPs as well |
| A3 | The cause | The way from the PC to each device follows the lines of the drawing. The **first device on the way that doesn't answer is the fault**; what stands behind it is *cut off with it* and raises nothing of its own. When nothing answers at all, the PC's own cable or the central hub is named |
| A4 | The CDPs from two sides | SIMOLA's own check goes over the station LAN, the PC's over the AWOS network. Together they tell *the way is broken, the computer runs* from *the computer doesn't answer anybody*. An answer shows that the computer is on, not that the AWOS program works |
| A5 | Problems panel, signed-in only | A radio link or a camera without an answer for 5 minutes: Major. The existing CDP items keep their severity and gain the sentence of A4. The PC silent for 10 minutes: Minor. **Client PCs raise nothing**, because somebody may switch them off. A second tick per device changes this |
| A6 | The PC is silent | Then the devices are *not measured*, never down. When the PC only couldn't send, its results arrive later and fill the gap |
| A7 | Where it is shown | On the system's own *Topologi*: a dot on each checked device, and under the drawing a section *Jaringan AWOS*. Not on the page *Jaringan*, where the drawings had it (Product Owner, 2027-01-02). Signed-in users only; addresses for Admins only. The public's drawing stays as it is. Lines: red to the fault, a fainter red for what it cut off, and a CDP's dot keeps SIMOLA's own view (after the trial on staging, 2027-01-02) |
| A8 | SLA and OLA | **Not touched** |
| A9 | History | Every minute is kept, as for the other networks (N10): about 14,000 small rows a day |
| A10 | LOGTEK | Nothing changes in this step. What it reads of the networks (FR-INT-005) can gain this later |
| A11 | Tambelan and AWS Digi | **Not from the PC; SIMOLA's server keeps them** (asked by the Product Owner on 2027-01-02, §3.1) |
| A12 | Tambelan's client PC | It stands at Stamet and is on the same Tailscale network as SIMOLA. SIMOLA shows it as *online* or *offline*, from the list its own Tailscale already receives: no ping, no new rule in Tailscale and nothing installed. It says that the PC is on and connected, not that its AWOS display works. It raises no problem, as the other client PCs |

This changes T3 of `topology.md`, which says that SIMOLA asks nothing on the AWOS network.

### 3.1 Why Tambelan and AWS Digi stay on the server

- **SIMOLA checks them already.** Every minute it knows whether it reaches Tambelan's CDP and AWS Digi's server, and it
  tells the causes apart. On 1 January 2027 from 22:56 to 23:23 UTC AWS Digi's server didn't answer and wrote no
  minutes, while both CDPs answered over the same LAN: so its server had stopped or lost power, and the
  station LAN worked.
- **The two AWOS networks use partly the same addresses**, those of the CDPs and the radio links among them. Tailscale
  on the PC could take over a route to Tambelan (Windows accepts such routes unless told otherwise), and a check meant
  for a device here would then reach one there.
- **It would join two networks that are apart today.** Tailscale would make the PC, and through it possibly the AWOS
  network, reachable from every device of that account, against B3 and B5.
- The PC would only add a view while SIMOLA's server is off. Nothing is lost then: the missed minutes are fetched
  afterwards, as on 1 January 2027.

## 4. The program on the PC

| # | Topic | Proposal |
|---|---|---|
| B1 | What it is | One readable PowerShell file and one task in Windows's own Task Scheduler. PowerShell is part of Windows, so no other software is installed. It starts with Windows, with nobody signed in, and starts again by itself if it stops |
| B2 | Its rights | It runs as Windows's *Local Service* account, which has few rights. An administrator is needed once, to install it. The vendor's account and the AWOS display program are left alone |
| B3 | Sending | Once a minute to SIMOLA's public address, encrypted, with a key of its own. **It only calls out: no port is opened and nothing can connect to it.** SIMOLA's answer holds the list of devices to check and nothing else |
| B4 | What SIMOLA can make it do | Ping the listed devices, nothing more. It takes no commands and doesn't update itself; a new version is installed by hand |
| B5 | Where it may go | Only addresses in the PC's own AWOS network, fixed when it is installed. Anything else in the list is refused on the PC itself, whatever SIMOLA says. The range that is off limits for SIMOLA is refused as well |
| B6 | Without a connection | It goes on checking, keeps up to 7 days of results, and sends them when SIMOLA answers again. Its times follow SIMOLA's clock, so a wrong clock on the PC does no harm |
| B7 | The key | A new kind of key on *Kunci aplikasi*: it hands in these results and reads the list of devices. It opens nothing else: no weather data, reports or settings. An Admin turns it off in one click. On the PC only the program and administrators can read it |
| B8 | Removing it | One command removes the task, the file, the key and the waiting results |

**On SIMOLA's side** the new address takes at most one small message at a time from a key of this kind, only for devices
on the list and for minutes of the last 7 days. A minute that is already stored is never changed.

**The price.** The PC joins two networks, and this adds a program on it that talks to the internet. B2 to B5 keep that
small: whoever stole the key could hand in false results and read the addresses of the ticked devices, no more.

## 5. Order

1. **A trial by hand, before anything is built.** The Product Owner starts the check once on the PC for ten minutes. It
   shows its results in the window, sends nothing and installs nothing. It tells which devices answer pings, whether
   the central hub answers, and how even the radio links are.
2. **SIMOLA's side**, on staging first. The PC can't reach staging, which is behind its own sign-in, so a stand-in on
   our server plays the PC there. It also plays the faults of §6.
3. **Production**, then the key, then the installation on the PC by the Product Owner with a written guide.

Each of these steps needs its own yes.

## 6. Checks before it is done

- Each of these gives the text in §3: one device down, one with others behind it, everything down, the PC silent, the PC
  silent but catching up, a CDP seen from one side only.
- The program refuses an address outside its network, and a list that isn't a list. A wrong or turned-off key gets
  nothing in and nothing out; other keys can't use the new address.
- After a restart of Windows it reports again without anybody signing in.
- A visitor sees no status, and a Viewer no address.
- KPI answers, laik operasi and the answers for other applications equal those from before.
- The PC's load and the AWOS display with the program running.

### 6.1 Where each is checked

- **On the build server, with every change:** the causes, the list of devices, what is refused, rights and keys, and the
  screens, with made-up data. The program itself runs there on a real Windows with its own PowerShell 5.1
  (`tools/awos-network/test_on_windows.py`): installed, run as *Local Service*, cut off, started again, removed.
- **On staging:** the same with the real drawing's shape and the stand-in `tools/awos_network_standin.py`, which makes up
  its answers. Staging's own data is not touched otherwise.
- **Only on the PC itself:** how the real devices answer, the restart of Windows and the PC's load
  (`docs/runbooks/awos-network.md`).

## 7. How it is built

- **The ticks stand beside the drawing** (`topology.checks`), by equipment, and not in it: earlier versions of SIMOLA
  can still read the drawing, and the public's answer can't carry them by mistake.
- **SIMOLA works out the cause when a round arrives**, by the drawing of that moment, and keeps it with the minute. A later
  change of the drawing doesn't rewrite what happened.
- **Each device is checked at its first address inside the program's network.** SIMOLA gives out private addresses only,
  none from a range that is off limits; the PC refuses everything outside its own network once more.
- **The PC sends how long ago each round was**, by a clock that only runs forward, so nothing depends on its time of day.
- **A CDP that doesn't answer the PC while SIMOLA still reads it** is its own problem, Major: the redundancy of the AWOS
  network may be gone, although data comes.
- **Tambelan's client PC** is read from the socket file of SIMOLA's own Tailscale, by an account that can't change
  anything there.

## 8. Questions for the Product Owner

- **Q1.** Is it right that the client PCs of OBS, Forecast and ATC raise no problem when they don't answer (A5)? Built so;
  a tick per device changes it at any time.
- **Q2.** Is the account on the PC an administrator, or is there another one for the installation (B2)?
- **Q3.** ~~May both CDPs get one ping a minute from the PC (A2)?~~ Yes, with the approval of 2027-01-02. Nothing is
  installed or opened on them.
