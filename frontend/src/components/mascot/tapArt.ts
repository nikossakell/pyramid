/**
 * Ταπ: το artwork, αντιγραμμένο από docs/design/tap/*.svg (πρωτότυπο έργο του PYRAMID) και ενσωματωμένο στο bundle: καμία
 * λήψη αρχείου την ώρα της εκτέλεσης. Τα χρώματα του περιγράμματος (#0B1230) και του καπακιού (#FF5A1F) έγιναν
 * currentColor / var(--tap-lid), ώστε να έρχονται από τα tokens (styles/tokens.css, «Ταπ»). Οι μικρές λεπτομέρειες του
 * σχεδίου (ρουζ, λάμψη, σταγόνα, εσωτερικό του κουτιού) μένουν όπως στο αρχείο.
 * Σταθερό περιεχόμενο: μπαίνει με v-html μόνο από εδώ, ποτέ κείμενο χρήστη ή server.
 */
export type FaceId = 'idle' | 'blink' | 'yum' | 'awkward' | 'look-down' | 'look-up' | 'dizzy' | 'sleepy' | 'shh' | 'bye'

const BLUSH = (rx: number, ry: number, cy: number, op: number) =>
  `<ellipse cx="62" cy="${cy}" rx="${rx}" ry="${ry}" fill="#FF7A59" opacity="${op}"/><ellipse cx="138" cy="${cy}" rx="${rx}" ry="${ry}" fill="#FF7A59" opacity="${op}"/>`

/** tap-faces.svg: ίδιες συντεταγμένες 200×200 με το #tap-face του tap-base.svg. */
export const FACES: Record<FaceId, string> = {
  idle: BLUSH(9, 5, 146, 0.45)
    + '<ellipse cx="80" cy="128" rx="8" ry="11" fill="currentColor"/><circle cx="82.5" cy="123.5" r="3" fill="#fff"/>'
    + '<ellipse cx="120" cy="128" rx="8" ry="11" fill="currentColor"/><circle cx="122.5" cy="123.5" r="3" fill="#fff"/>'
    + '<path d="M94 148 q6 5 12 0" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>',
  blink: BLUSH(9, 5, 146, 0.45)
    + '<path d="M72 129 h16 M112 129 h16" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>'
    + '<path d="M94 148 q6 5 12 0" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>',
  yum: BLUSH(10, 6, 144, 0.6)
    + '<path d="M71 131 q9 -12 18 0 M111 131 q9 -12 18 0" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>'
    + '<ellipse cx="100" cy="149" rx="7" ry="6" fill="currentColor"/><ellipse cx="100" cy="152" rx="4" ry="2.5" fill="#FF7A59"/>',
  awkward: BLUSH(9, 5, 146, 0.7)
    + '<ellipse cx="86" cy="128" rx="7" ry="10" fill="currentColor"/><circle cx="88" cy="124" r="2.5" fill="#fff"/>'
    + '<ellipse cx="126" cy="128" rx="7" ry="10" fill="currentColor"/><circle cx="128" cy="124" r="2.5" fill="#fff"/>'
    + '<path d="M93 150 h14" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>'
    + '<path d="M152 100 q6 9 0 13 q-6 -4 0 -13z" fill="#7FC8FF" stroke="currentColor" stroke-width="2.5"/>',
  'look-down': BLUSH(9, 5, 146, 0.45)
    + '<ellipse cx="80" cy="133" rx="8" ry="10" fill="currentColor"/><circle cx="81" cy="137" r="2.5" fill="#fff"/>'
    + '<ellipse cx="120" cy="133" rx="8" ry="10" fill="currentColor"/><circle cx="121" cy="137" r="2.5" fill="#fff"/>'
    + '<path d="M95 152 q5 -3 10 0" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>',
  'look-up': BLUSH(9, 5, 146, 0.45)
    + '<ellipse cx="80" cy="124" rx="8" ry="11" fill="currentColor"/><circle cx="81" cy="117" r="3" fill="#fff"/>'
    + '<ellipse cx="120" cy="124" rx="8" ry="11" fill="currentColor"/><circle cx="121" cy="117" r="3" fill="#fff"/>'
    + '<ellipse cx="100" cy="148" rx="4" ry="4" fill="currentColor"/>',
  dizzy: BLUSH(9, 5, 146, 0.45)
    + '<path d="M80 128 a2 2 0 0 1 4 0 a4 4 0 0 1 -8 0 a6 6 0 0 1 12 0 a8 8 0 0 1 -16 0" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>'
    + '<path d="M120 128 a2 2 0 0 1 4 0 a4 4 0 0 1 -8 0 a6 6 0 0 1 12 0 a8 8 0 0 1 -16 0" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/>'
    + '<path d="M92 150 q4 -4 8 0 q4 4 8 0" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>',
  sleepy: BLUSH(9, 5, 146, 0.35)
    + '<path d="M71 128 q9 8 18 0 M111 128 q9 8 18 0" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>'
    + '<ellipse cx="100" cy="150" rx="3.5" ry="2.5" fill="currentColor"/>',
  shh: BLUSH(9, 5, 146, 0.45)
    + '<path d="M71 130 q9 -9 18 0 M111 130 q9 -9 18 0" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>'
    + '<circle cx="100" cy="150" r="3" fill="currentColor"/>'
    + '<rect x="97" y="136" width="6" height="22" rx="3" style="fill:var(--tap-lid)" stroke="currentColor" stroke-width="2.5"/>',
  bye: BLUSH(9, 5, 146, 0.5)
    + '<path d="M71 130 q9 -9 18 0" fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round"/>'
    + '<ellipse cx="120" cy="128" rx="8" ry="11" fill="currentColor"/><circle cx="122.5" cy="123.5" r="3" fill="#fff"/>'
    + '<path d="M92 147 q8 8 16 0" fill="none" stroke="currentColor" stroke-width="4" stroke-linecap="round"/>',
}

export type PropId = 'sweat' | 'zzz' | 'wifi-off' | 'card' | 'ball' | 'hand'

/** tap-props.svg: κάθε prop στο δικό του viewBox (πλάτος, ύψος) και το σχέδιό του. */
export const PROPS: Record<PropId, { w: number; h: number; art: string }> = {
  sweat: { w: 20, h: 26, art: '<path d="M10 2 q8 12 0 20 q-8 -8 0 -20z" fill="#7FC8FF" stroke="currentColor" stroke-width="2.5"/>' },
  zzz: { w: 40, h: 40, art: '<path d="M4 26 h10 l-10 10 h10 M20 10 h8 l-8 8 h8 M30 2 h6 l-6 6 h6" fill="none" stroke="#C9D2F0" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>' },
  'wifi-off': { w: 40, h: 40, art: '<g fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round"><path d="M6 14 q14 -12 28 0"/><path d="M11 20 q9 -8 18 0"/><path d="M16 26 q4 -4 8 0"/></g><circle cx="20" cy="31" r="2.5" fill="currentColor"/><path d="M6 36 L34 6" style="stroke:var(--tap-lid)" stroke-width="4" stroke-linecap="round"/>' },
  card: { w: 40, h: 52, art: '<rect x="3" y="3" width="34" height="46" rx="6" fill="#FFFFFF" stroke="currentColor" stroke-width="3"/><rect x="9" y="9" width="22" height="22" rx="4" style="fill:var(--tap-chip)"/><rect x="9" y="36" width="22" height="4" rx="2" fill="#C9D2F0"/>' },
  ball: { w: 40, h: 40, art: '<circle cx="20" cy="20" r="16" fill="#FF8A3D" stroke="currentColor" stroke-width="3"/><path d="M4 20 h32 M20 4 v32 M9 9 q8 11 0 22 M31 9 q-8 11 0 22" fill="none" stroke="currentColor" stroke-width="2.5"/>' },
  hand: { w: 30, h: 30, art: '<path d="M6 24 q-2 -10 6 -14 l8 -4 q4 -1 4 3 l-6 4 q8 0 6 6 q-2 8 -12 7z" style="fill:var(--tap-lid)" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round"/>' },
}
