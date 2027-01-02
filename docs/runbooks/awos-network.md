# Runbook: the check of the AWOS network from inside (PRD v2.43, FR-NET-005 to FR-NET-007)

A small program on the technicians' PC at Stamet pings the ticked devices of the AWOS network once a minute and sends the
results to SIMOLA (`docs/design/awos-network.md`). Nothing is installed or opened on the CDPs or any other device. This
repository is public: no address, key or equipment name of the station belongs in this file.

## 1. Choose the devices, in SIMOLA

1. *Topologi* of the system → *Atur diagram*. Open the PC that will check and tick *Komputer ini yang memeriksa jaringan AWOS*.
2. Open each device and tick *Periksa setiap menit*. It needs an address in that network. Tick *Tampilkan di Masalah* for
   what should never be off; leave it off for client PCs.
3. Save. The list on the PC follows within a minute, now and after every later change.

Leave out what never answers, such as a hub without an address of its own: it would stay red and hide what stands behind
it.

**A device that is on SIMOLA's own Tailscale** (an address that starts with 100.) is not pinged: ticking it shows whether
Tailscale sees it online. That works without the program.

## 2. Make the key

*Admin* → *Kunci aplikasi* → *Buat kunci*, kind *Hasil periksa jaringan AWOS*. It is shown once. Keep that page open until the
program asks for it, paste it there, and nowhere else.

## 3. Install, on the PC

Needs an account that may act as administrator, once. About five minutes.

1. Get `tools/awos-network/awos-network.ps1` of the version that runs in production onto the PC, for instance in
   *Downloads*. It is a text file: it can be read first.
2. Right-click the Start button → *Terminal (Admin)*.
3. Start it, with the AWOS network in the place of the example:

   ```bat
   powershell -ExecutionPolicy Bypass -File "$HOME\Downloads\awos-network.ps1" -Install -Network 10.1.2.0/24
   ```

   In the older *Command Prompt*, write `%USERPROFILE%` instead of `$HOME`. When Windows asked for another account's
   password in step 2, `$HOME` is that account's folder: write the file's full path instead.
4. Paste the key when it asks. It stays hidden.

It asks SIMOLA for the list first. With a wrong key, or without a connection, it says so and installs nothing. When all is
well it shows the first round: how many devices answered. Delete the downloaded file afterwards; the program has its own
copy in *Program Files*.

Then look at the system's *Topologi* in SIMOLA: *Jaringan AWOS*, under the drawing, fills within two minutes.

## 4. How is it doing?

In a window with administrator rights, from the program's own folder:

```bat
powershell -ExecutionPolicy Bypass -File "C:\Program Files\SIMOLA AWOS network\awos-network.ps1" -Status
```

`-Test` in the place of `-Status` checks every device once, shows the answers and sends nothing.

| It says | Meaning | What to do |
|---|---|---|
| *SIMOLA refuses the key (401)* | The key was turned off or replaced | Make a new key and install again (§3); the waiting results are kept |
| *no connection with SIMOLA* | The PC has no internet, or SIMOLA is being updated | Nothing: it keeps up to 7 days and sends them later |
| *devices in the list are outside this network* | A ticked device has an address elsewhere | Correct its address in the topology, or take the tick away |
| *Not installed*, though it is | The window has no administrator rights | Open it with *Run as administrator* |

## 5. A new version, another network, or away with it

- **New version or another network:** install again as in §3, with the same key or a new one. What waits is kept.
- **Remove it:**

  ```bat
  powershell -ExecutionPolicy Bypass -File "C:\Program Files\SIMOLA AWOS network\awos-network.ps1" -Remove
  ```

  The task, the program, the key and all its files are gone. Then turn the key off in SIMOLA and take the tick off the PC
  in the topology, or SIMOLA goes on saying that it doesn't report.
- **The PC is replaced or stolen:** turn the key off first.

## 6. What SIMOLA says, and what it means

- **A device doesn't answer, and others were cut off with it:** look at the first one. What stands behind it can't be seen.
- **Nothing answers:** the PC's own cable or the hub it is plugged into.
- **The PC doesn't report:** it is off, offline or the program stopped. The devices then count as *not measured*, not as down.
- **A CDP answers the PC but not SIMOLA:** the CDP is on; the way between SIMOLA and the AWOS network is broken. Its files
  are read when it is back.
- **A CDP doesn't answer from either side:** it is off or unplugged.

None of this is in SLA, OLA or any report.

## 7. On staging

The PC can't reach staging. `tools/awos_network_standin.py` plays it there, with made-up answers and faults, and a key made
on staging. Turn that key off afterwards. Never point it at production.

## 8. On the server

- `SIMOLA_FORBIDDEN_NETS` must be set for the api and the worker as it is for the network check: no address in it is ever
  given out.
- The worker reads which devices are online from the socket file of SIMOLA's own Tailscale (volume `tailnet-socket`, read
  only). Without it those devices are *not measured*, and everything else works.
