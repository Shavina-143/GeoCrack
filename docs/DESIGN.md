# GeoCrack design: dark lime dashboard

Reference: the "Dwison" dark dashboard image. The values below are the ones in `web/src/styles.css`; if the two ever differ, the CSS is right.

## 1. Visual theme and atmosphere
A near-black control room on an emerald ground, with lime for the one thing to do next. Big numbers, rounded slate cards, few borders.
Keywords: dark, calm, precise, glowing edge. One loud thing per page: the ground map on the start screens, the status card on the resident home, the queue for officers.

Two rules come before looks:
1. Red, amber and yellow mean a danger level and nothing else.
2. Lime and emerald are the brand. They never mean "safe". "No warning" and "unknown" are neutral grey.

## 2. Color palette and roles
```css
:root {
  --mist: #0E1113;  --paper: #171B1E;  --raised: #1F252A;  --field: #101416;  --mist-2: #262D32;  --line: #2C343A;
  --ink: #F2F5F1;   --muted: #A0AAAE;  --ink-3: #6C777D;
  --reef: #B4F652;  --solid: #B4F652;  --solid-2: #CDFF85;  --on-solid: #10150A;  --reef-soft: #1E2A17;
  --emerald: #0FA968;  --emerald-2: #0A5A3C;  --emerald-3: #07271C;
  --red: #D8362D;  --amber: #FF9A33;  --yellow: #FFD23F;  --rain: #5AA9E6;
  --red-ink: #FFB7B0;  --amber-ink: #FFCB8C;  --yellow-ink: #FFE58A;
  --stage-1: #E4FFB8;  --stage-2: #B4F652;  --stage-3: #7FC93F;  --stage-4: #4F9A36;  --stage-5: #6C777D;
  --lime-rgb: 180 246 82;  --bg-rgb: 14 17 19;  --shadow-rgb: 0 0 0;
}
```
| Token | Use |
|---|---|
| `--mist` / `--paper` / `--raised` | page / card / card on a card, KPI, bar |
| `--solid` + `--on-solid` | main button, active tab. Dark text on lime, never white |
| `--emerald*` | window ground, "Needs action" card, report card, map, chart fill |
| `--lv`, `--on`, `--lv-soft`, `--lv-ink` | set by `.lv-red`, `.lv-amber`, `.lv-yellow`; always with the number 3, 2 or 1 and a word |
| `--stage-1..5` | the five workflow stages, light to dark; resolved is grey |
| `--rain` | measured rain, so rain is never mistaken for a danger level |

## 3. Typography rules
`--font: 'Yaldevi Variable', 'Noto Sans Tamil Variable', 'Noto Sans Sinhala', system-ui, sans-serif`

Yaldevi was made in Sri Lanka and covers Sinhala and Latin. Both main fonts are bundled through npm (`@fontsource-variable`), so there is no Google Fonts request and the app works offline.

| Role | Size | Weight |
|---|---|---|
| Number on a KPI card | 2.3rem | 650 |
| Page title | 1.5 to 2rem | 650 |
| Card title | 1.05 to 1.15rem | 650 |
| Body | 1rem (15px; 13.5px on officer laptops) | 450 |
| Small | .92rem | 450 |

Line height is 1.5 in English and 1.65 in Sinhala and Tamil (1.4 for headings, because the letters are taller). No gradient text, no text shadow, no all-caps.

## 4. Component stylings
| Part | Default | Hover | Active | Focus | Disabled |
|---|---|---|---|---|---|
| Main button | lime, dark text, pill | `--solid-2` | scale .98 | 3px lime ring, 3px gap | 45% opacity |
| Plain button | slate, `--line` border | `--ink` border | scale .98 | same ring | 45% opacity |
| Danger button | `--red`, white text | darker red | scale .98 | same ring | 45% opacity |
| Tab, dock, language | muted text | ink text | lime pill, dark text | same ring | not used |
| Card that opens | `--paper`, 1px line | brighter edge | scale .98 | same ring | not used |
| Input | `--field`, 1px line | `--ink` border | not used | same ring | 45% opacity |

- **KPI card:** label on top, number below. A zero is muted. "Needs action" gets the emerald glow when it is above zero.
- **Donut** (cases by stage): total in the middle, every count in the list beside it.
- **Area chart** (new cases a day): point at it or use the arrow keys to read a day. A hidden table carries the same numbers for screen readers.
- **Rain gauge:** measured rain in blue against the 75, 100 and 150 mm lines. Shows a demo label when the rain is demo data.
- **Notice:** neutral by default. "No NBRI warning" uses this, never green.

## 5. Layout principles
- Officer overview: menu, main column of 12, and a side column (NBRI, latest activity, emergency numbers) from 1280px.
- Order: KPIs, then queue (7) beside the map (5), then charts, then all reports. Red cases always come first in the queue.
- Resident home: status, where I am, report, emergency, everything else.
- Gaps of .8rem inside the grid and 1.5rem between groups. Radius 10, 14, 18px; pills for buttons.

## 6. Depth and elevation
Depth comes from lighter surfaces, not shadows: page, card, raised card. Shadows only on things that float (dock, menu, chat, side panel). From 1200px the app sits in a rounded window on the emerald ground. Backdrop blur stays at 14px or less.

## 7. Animation and interaction
Level L2, using the `motion` library already in the project.
- Easing `cubic-bezier(.2, .7, .2, 1)`, 150 to 250ms for controls.
- The lime pill slides between tabs. The start-screen ground is one WebGL canvas.
- `prefers-reduced-motion: reduce` turns off all CSS animation and transitions.

## 8. Do's and don'ts
Do
- Show every level as colour, number and word together.
- Keep Emergency and 117 reachable before language choice and without sign-in.
- Mark demo data where it is shown.
- Check each new screen in Sinhala and Tamil; they run longer than English.

Don't
- Don't use red, amber or yellow for decoration, charts of anything else, or ordinary buttons.
- Don't use lime, emerald or any green to say "safe" or "no warning".
- Don't write "safe" about a place or slope.
- Don't put white text on lime.
- Don't add wording in one language only.
- Don't hide a failed or missing reading; show it in grey and say so.
- Don't add a second glowing card to a page.

## 9. Responsive behavior
| Width | What changes |
|---|---|
| 1280px and up | side column on the right |
| 1200px and up | window frame on the emerald ground |
| up to 1100px | overview becomes one column |
| up to 960px | officer menu becomes a drawer; resident dock moves to the bottom |
| up to 800px | the Emergency card is dropped on home, because the dock has it; language buttons are 44px |
| up to 720px | KPI cards in two rows; donut above its list |

Phone rules: no sideways scrolling at 375px, and the report button is on the first screen in all three languages.
