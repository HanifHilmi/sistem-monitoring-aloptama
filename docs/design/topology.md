# SIMOLA design: topology of a system

**Status:** approved by the Product Owner on 2026-12-30 from a working mockup, and built the same day (PRD v2.33,
FR-REG-010, D:TOPO). Asked on 2026-12-29, instead of a plain list of the supporting equipment in the system's menu. On
staging and production since 2026-12-29 (UTC); AWOS CAT.III's drawing is loaded on production. The kinds of lines and their
ways (T10) followed the same day, the ways around boxes and the cloud network (T11), the one name for equipment (T12)
and the several addresses (T13) on 2026-12-30.

## 1. Why

The supporting equipment (`equipment.md`) can only be found under *Admin*. An Admin looks for it in the system's own menu,
and a Viewer has no list at all. A diagram also shows what a list can't: what hangs on what.

## 2. Decisions (D:TOPO)

| | Topic | Decision |
|---|---|---|
| T1 | Where | *Topologi* in each system's menu, after its sites. Everybody sees the saved drawing (PO, 2026-12-29): names, areas and lines. The public gets **no address, no details and no status**, and nothing opens. A Viewer opens the details, without addresses |
| T2 | What stands in it | Three kinds of things: the system's **supporting equipment** (opens its page), what SIMOLA **measures** (a site with its sensors, AFTN), and things that are **only in the drawing**, such as a hub or a camera, with a dashed border. One item can stand in more than one place under its own label, such as a radio link with an end at Stamet and one at ATC. Areas group them. The runway is a plain strip: the sites stand beside it, never on it. Lines: T10 |
| T3 | Status | A dot only where SIMOLA has data: the computers it reads, the sites, AFTN. Everything else has no dot, which means *not monitored*, never *normal*. When a site's data stops, its path turns red up to the receiver, and the text says that the cause can't be told from here. SIMOLA asks nothing on the AWOS network for this: no ping and no program (changed in PRD v2.43: devices an Admin ticks are checked from a computer inside that network, `awos-network.md`). The BMKG intranet stands in the drawing too; its server has a dot where the *Jaringan* page checks it (`network.md`, N12), and the drawing itself never connects to anything |
| T4 | Changing it | Admins only: drag, connect, group, take out, undo. Nothing is saved before *Simpan*. Equipment taken out goes back to the tray and is never deleted. Every save is audited; when somebody else saved meanwhile, the later one is told instead of overwriting |
| T5 | Addresses | Typed by an Admin while editing, and shown to Admins only (PO, 2026-12-29), at once since v2.37 (T13). The server leaves them out of every other answer instead of the page hiding them. A name that looks like an address is refused, because names are public. Not in the audit log's text, not for other applications, never in this repository |
| T6 | The first drawing | **A blank sheet** (PO, 2026-12-30): an Admin begins with an empty diagram, and everything the system has waits in the tray. Nothing is arranged automatically. Until a drawing is saved, signed-in users find the equipment in the list, and **the public sees nothing**: no name becomes public by itself. A system whose topology exists on paper is prepared from it as a private file (`simola import-topology`), and an Admin corrects it |
| T7 | A list too | *Diagram* and *Daftar* are two views of the same page. The list goes by area, names what each thing is connected to, and serves phones, screen readers and whoever searches a name |
| T8 | Phone and keyboard | On a phone: looking, moving and zooming, without editing. By keyboard: Tab, Enter, arrow keys, Delete and Ctrl+Z; a line is made in the thing's own form (*Sambungkan ke*). Ctrl and the wheel zooms; the wheel alone scrolls the page |
| T9 | Counted | Nothing. No figure, no laik operasi, no problem and no other application's answer changes |
| T10 | Lines (PO, 2026-12-30, PRD v2.34) | Five kinds: **LAN cable, wireless LAN, serial, radio, power**. A cable is an unbroken line, also for power; what goes through the air is dashed. Serial is a double line and power a thick one, so no kind is known by its colour alone. **Cables never join:** each has its own place on the box and its own track, a cable that can go straight does, and one that has to cross another goes over it with a small bridge. The page works the ways out; only which things are connected, and how, is saved. Lines saved as *cable* before are LAN cables now |
| T11 | Boxes in the way, and the cloud (PO, 2026-12-30, PRD v2.35) | A cable goes **around a box between its two ends**: beside the usual form (straight, or two turns between the boxes) it can leave both boxes on the same side and pass around them, or turn once. The usual form stays wherever nothing is in the way. Where boxes stand so close that no way is free, a cable can still pass behind one. A sixth kind, **cloud network**, in long dashes: the internet, a VPN, BMKG's intranet at a provider. It takes its way like a cable. Radio and wireless LAN stay straight |
| T12 | One name (PO, 2026-12-30, PRD v2.36) | Recorded equipment has **one name, in the registry and in the drawing**. An Admin changes it in either place, and it changes in both; from the drawing when it is saved. A label that differs from the registry, as before, is no longer possible. Equipment drawn in two places has the same name in both, so two devices, such as the two ends of a radio link, are two records. A page opened before somebody else renamed equipment doesn't bring the old name back: only a name changed on that page is sent. Sites, AFTN and the intranet server aren't in the equipment list; they can still be called something else in the drawing |
| T13 | Several addresses (PO, 2026-12-30, PRD v2.37) | Up to **6 addresses for one thing**, each on a line of its own in the editor, the details and the list. They are kept as one text with commas between them, so drawings and import files from before stay valid. An Admin sees them **at once**; *Sembunyikan alamat* hides them until the page is opened again, for showing the drawing to somebody else. A box has room for two lines under a short name and one under a long name; the rest is counted (*+1*). A problem is said before any address, so an address never hides one |

## 3. Storage

One row per system: the drawing as JSON (areas, things, lines, positions), its version, who saved it and when. Equipment
and sites are kept by their id, and equipment without a name (T12), so a new name or code shows at once, and deleted equipment
leaves the drawing. The server
checks sizes, kinds and ids before it saves. No new package: the mockup shows that the browser's own means are enough.

## 4. Checks before release

- A visitor's answer holds names, pictures, places on the page and lines, and nothing else: no address, status, code or part, also not of things still waiting in the tray. A Viewer's answer has no address. Neither can save.
- Two Admins at once: the later save is refused with a message, and nothing is lost on the screen.
- Deleting or ending equipment leaves a drawing that still opens.
- KPI answers, laik operasi and the answers for other applications equal those from before.
- Keyboard, screen reader names, both themes, both languages, and 200 % text (`readability.md`).
