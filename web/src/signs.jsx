/* Small pictures of what to look for. Drawn here, so they load with the page and work without signal.
   The slope is the same in every slope picture; only the sign itself changes. */
const C = { sky: '#EAF4F5', hill: '#BFD8D2', hill2: '#A5C8C0', earth: '#C79A6B', earth2: '#9C7148', road: '#90A2A8', line: '#FFFFFF', rock: '#6A7F87', rock2: '#8FA3AA',
  tree: '#2F7F5F', trunk: '#7A5636', water: '#5C9AC6', ink: '#14313A' }
const Slope = () => <><rect width="120" height="76" fill={C.sky} /><path d="M0 26 Q40 14 70 40 T120 58 V76 H0Z" fill={C.hill} /></>
const Road = () => <><rect width="120" height="76" fill={C.sky} /><path d="M0 34 Q30 18 58 30 T120 22 V76 H0Z" fill={C.hill} /><path d="M44 30 H72 L104 76 H12Z" fill={C.road} /><path d="M58 34v7M58 47v9M58 62v12" stroke={C.line} strokeWidth="3" /></>
const Tree = ({ x, y, r }) => <g transform={`translate(${x} ${y}) rotate(${r})`}><rect x="-2" y="-18" width="4" height="20" fill={C.trunk} /><path d="M0 -44 L12 -14 H-12Z" fill={C.tree} /></g>

const ART = {
  crack: <><Slope /><path d="M8 40 L26 35 L34 43 L52 40 L60 50 L80 50 L90 60 L112 62" fill="none" stroke={C.ink} strokeWidth="5" strokeLinejoin="round" /><path d="M20 56 L36 54 L46 62 L64 62" fill="none" stroke={C.ink} strokeWidth="3" strokeLinejoin="round" /></>,
  tree: <><Slope /><Tree x="28" y="26" r="24" /><Tree x="58" y="38" r="32" /><Tree x="90" y="54" r="20" /></>,
  edge: <><rect width="120" height="76" fill={C.sky} /><path d="M0 34 H66 Q88 34 88 48 Q100 50 98 62 Q104 70 100 76 H0Z" fill={C.earth} /><rect y="27" width="70" height="9" fill={C.road} /><path d="M4 31.5h10M22 31.5h10M40 31.5h10" stroke={C.line} strokeWidth="2.5" /><path d="M74 42 Q82 44 80 52 M86 56 Q93 60 90 68" fill="none" stroke={C.earth2} strokeWidth="3.5" strokeLinecap="round" /></>,
  seep: <><Slope /><path d="M44 34 Q58 40 60 52 T88 76 H56 Q48 60 38 50 T44 34Z" fill={C.earth2} /><path d="M50 42 Q56 52 66 60 M56 60 Q62 68 72 74" fill="none" stroke={C.water} strokeWidth="3.5" strokeLinecap="round" /></>,
  rocks: <><Road /><path d="M34 62 L42 46 L58 44 L66 58 L60 68 H40Z" fill={C.rock} /><path d="M62 66 L68 52 L80 52 L88 64 L82 71 H66Z" fill={C.rock2} /><path d="M26 71 L30 64 L38 66 L38 73Z" fill={C.rock2} /></>,
  mud: <><Road /><path d="M0 20 Q26 24 40 40 T92 60 Q98 70 80 72 H0Z" fill={C.earth} /><path d="M10 42 Q28 46 40 58 M30 34 Q44 44 60 54" fill="none" stroke={C.earth2} strokeWidth="3.5" strokeLinecap="round" /></>,
  fallen: <><Road /><path d="M4 56 L92 48" stroke={C.trunk} strokeWidth="7" strokeLinecap="round" /><path d="M62 36 L112 44 L66 66Z" fill={C.tree} /></>,
  collapse: <><Road /><path d="M62 38 L56 46 L66 54 L54 62 L62 76 H110 L88 44Z" fill={C.earth2} /><path d="M62 38 L56 46 L66 54 L54 62 L62 76" fill="none" stroke={C.ink} strokeWidth="3.5" /></>,
  flood: <><Road /><path d="M0 48 q8 -5 15 0 t15 0 t15 0 t15 0 t15 0 t15 0 t15 0 t15 0 V76 H0Z" fill={C.water} /><path d="M6 60q8 -5 15 0t15 0M58 66q8 -5 15 0t15 0" fill="none" stroke="#fff" strokeWidth="2.5" /></>,
  other: <><Road /><path d="M60 24 L84 66 H36Z" fill="#FACC15" stroke={C.ink} strokeWidth="3.5" strokeLinejoin="round" /><path d="M60 38v13M60 58v1" stroke={C.ink} strokeWidth="4.5" strokeLinecap="round" /></>,
}
export const SignArt = ({ n }) => <svg className="sign-art" viewBox="0 0 120 76" aria-hidden="true">{ART[n]}</svg>
