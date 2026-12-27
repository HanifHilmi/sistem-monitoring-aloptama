# SIMOLA design: readable screens (phones, light theme, text size)

**Status:** decided, 2026-12-27 [D:READ]. The Product Owner approved five before/after drawings made with production's
public figures: the board on a phone, a row's calendar, the dashboard on a phone, the light theme, and larger text on
computers. PRD v2.25 (NFR-ACC-001, UX-006).

## What was wrong (production, 2026-12-27)

- **Phones (390 px):** the base text was 14 px, so labels came out at 8 to 10 px. On AWOS CAT. III's board 116 of 132
  texts were under 11 px, and 904 of 912 buttons under 24 px, because each of the 31 days in a row was its own button.
- **Light theme:** one colour did two jobs, a cell's fill and a text. Amber on white has a contrast of 1.9:1, red 4.0,
  grey 4.3 and green 4.4; WCAG AA asks for 4.5.
- **Computers:** 199 of the board's 220 texts were under 11 px.

## Decisions

**Text size.** The base is 16 px everywhere (`html` in `styles/main.css`), and the smallest text is `0.6875rem`, 11 px.
Never write a smaller one. Wall screens keep their own rule: the text follows the screen's width and height, so the
board fits one screen. On a 1920 × 1080 screen the board still fits; at 1440 × 900 it needs a short scroll.

**Colours as text.** `text-ok`, `text-warn`, `text-bad`, `text-flag` and `text-detect` read `--s-*-text`, which are
darker than the fills in the light theme and the same as them in the dark theme. `bg-*` and `border-*` keep the fills.
Text on a filled cell uses `text-on-full`, `text-on-warn` and `text-on-bad`. Components need no theme of their own.

**The board on a phone.** `components/MatrixPhone.vue`, shown by `usePhone()` below 640 px; the grid isn't rendered.
- One button per row: the full name, the days as a strip, the percentage and the minutes lost.
- A site's components at the good level or better fold into one line ("7 komponen, semua ≥ 99 %"). A component without
  a figure is never folded: "no data" must not look like "fine".
- A row opens the panel with its calendar first (`components/RowCalendar.vue`), then its outages. A square is a day
  (seven to a row, from Monday), or a week or month in a longer period, with the minutes lost. A day opens its minutes.

**Touch.** On phones `.btn` is 44 px high, `.icon-btn` and `.seg` buttons 40 px. A link that stands alone gets the
class `tap` (40 px). The day numbers above AWS Digi's daily strips stay narrow; the card's buttons for the day before
and after do the same thing.

**Between a phone and a computer.** The menu bar becomes ☰ below 1280 px, because larger text no longer fits beside
the user's name. Below 1280 px the grid and the daily strips number only every fifth day, and week and month cells
leave out their figure (the read-out has it).

## Tests

`e2e/readability.spec.ts` opens the public pages, the pages for signed-in users and the Admin pages in both themes, in
both languages, on a phone and on a computer. It fails on a text under 11 px, a contrast under 4.5:1 (3:1 for large
text) or a page wider than the screen. It also follows a row to its calendar and a day on a 360 px phone, and checks
that the days add up to the minutes the row lost. `src/components/phoneBoard.test.ts` covers folding and the calendar.
