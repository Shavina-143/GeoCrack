# GeoCrack design rules

One light look on every screen, taken from the login page. No black or dark themes. All values are in
`web/src/styles.css` (colours, type, base parts) and `web/src/theme.css` (each screen).

## The idea

**Warning first.** The first thing on every screen is what is happening now and what to do. A person should
understand it in three seconds, outside, in the sun, with one hand.

The one decorated thing is the login page: cracked terrain with the logo on a white card. Everything else stays quiet.

**Logo:** the pin and phone picture, chosen by the team on 2 January 2027. Big files are in `docs/logo`. In the app: `logo-full.webp`
on the login and loading screens, `logo-mark.webp` with `logo-name.webp` in the top bar (only the mark on a phone), and the icon files
for the home screen. Always on white or a very light colour. After changing a picture, raise the `?v=` number and `SHELL` in `sw.js`.

## Colours

| Name | Value | Used for |
|---|---|---|
| `--mist` | `#F1F5F6` | page background |
| `--paper` | `#FFFFFF` | cards |
| `--ink` | `#14313A` | text |
| `--muted` | `#465E66` | second-line text |
| `--reef` | `#0B5C61` | main buttons, links, the selected tab |
| `--edge` | `#6F878E` | borders of text boxes |
| `--red` `#C62828`, `--amber` `#F59E0B`, `--yellow` `#FACC15`, `--green` `#0B6B45` | | danger levels and emergency only |

- Red, amber, yellow and green mean danger. They are never decoration.
- A colour never stands alone: there is always an icon and a word with it.
- Text on red, teal and green is white. Text on amber and yellow is dark, because white is not readable there.

## Type and size

- Yaldevi for Sinhala and English, Noto Sans Tamil for Tamil. Body text 16px, never below 14px.
- Everything that can be tapped is at least 48 × 48px.
- On a phone the menu is at the bottom, under the thumb. Emergency is always its last button.
- Corners: 10px small, 14px cards, 22px large panels.

## Parts

| Part | Rule |
|---|---|
| Warning card | level, what is happening, "What to do", one button, 117 |
| Report flow | three steps: what you see (picture cards), photo, place. One button at the bottom |
| Tracker | Submitted, Assigned, Dispatched, Resolved. Icon and word on every step |
| Map pin | white outline, icon and a short word. Danger pins sit above cleared ones. The same list is under the map |
| Officer case | one case at a time, the evidence, one main button, Dismiss with a reason |
| Drive warning | full screen: distance, what, what to do. Shown and spoken only after an officer confirms |
| Test and demo data | a dashed tag that says so, everywhere it appears |

## Words

- Say what is happening, then what to do: "Rocks on the road ahead. Slow down now."
- A button says what it does: "Confirm and alert residents", not "Submit".
- An error says how to fix it: "Mobile number must look like 07XXXXXXXX."
- Never say that a place is safe. GeoCrack does not know that.
- All words are in `core/web_text*.py` in three languages. The new Sinhala and Tamil lines are drafts until a
  fluent speaker has checked them.

## Checked on 31 December 2026

At 375px and 1280px wide, in Sinhala, Tamil and English for the citizen screens, and in English for the officer:
text contrast (WCAG AA), 48px targets, names and labels on every control, heading order, keyboard focus, no
sideways scrolling. Also at 320px wide. **Not checked:** a real screen reader, and real phones in sunlight.
