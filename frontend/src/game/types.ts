// Τύποι του Fridge Fight: δεδομένα (cards/foes/levels.json) και κατάσταση μάχης. Όλοι οι αριθμοί είναι τιμές
// παιχνιδιού (παγάκια, δευτερόλεπτα, pixel του ταμπλό 390 × 456), ποτέ θρεπτικά (R1).

export type WorldId = 'day' | 'night' | 'freezer'
export type CardRole = 'ice' | 'shoot' | 'wall' | 'control' | 'burst' | 'support'
export type FoeRole = 'basic' | 'swarm' | 'armored' | 'fast' | 'special' | 'boss'
export type RuleId = 'door-opens' | 'door-opens-often' | 'dark' | 'blackout' | 'cold' | 'blizzard' | 'low-ice'
export type ModifierId = 'half-ice' | 'deck-4' | 'no-tap-move' | 'fast-foes' | 'foreign-rule' | 'mini-boss'

export type CardParams = Record<string, number | boolean | string>

export interface CardDef {
  id: string
  food_id: string
  name_el: string
  /** 0: από την αρχή. 1–3: ομάδα πακέτων, ανοίγει με τις ημέρες καταγραφής (backend/rule_engine/card_rules.py). */
  set: 0 | 1 | 2 | 3
  cost: number
  cooldown_s: number
  hp: number | null
  role: CardRole
  status: string
  params: CardParams
  effect_el: string
}

export interface FoeDef {
  id: string
  name_el: string
  world: WorldId
  role: FoeRole
  hp: number
  speed_px_s: number
  bite_per_s: number
  status: string
  behaviour: string
  /** Τι κάνει και πώς τον σταματάς, για το παιδί (οδηγίες του παιχνιδιού, PDF). */
  about_el: string
  tip_el: string
}

export interface LevelDef {
  level: number
  name_el: string
  world: WorldId
  duration_s: number
  clock: [string, string]
  shelves: 2 | 3 | 4
  deck_size: number
  foe_hp_multiplier: number
  boss_hp_multiplier?: number
  rule: RuleId | null
  modifier: ModifierId | null
  introduces: string | null
  waves: [number, string][]
  bot_win_rate_draft?: number
}

export interface BattleConfig {
  start_ice: number
  start_ice_level_1: number
  falling_ice_every_s: number
  falling_ice_every_s_levels_1_3: number
  falling_ice_lifetime_s: number
  lids: number
  tap_move_cooldown_s: number
  tap_move_boss_damage: number
}

// ---------- κατάσταση μάχης (όχι reactive: η Vue δεν την παρακολουθεί) ----------

export interface Unit {
  id: number
  card: CardDef
  c: number
  r: number
  x: number
  hp: number
  mx: number
  oneUse: boolean
  cd: number
  born: number
  act: number          // χρόνος της τελευταίας δράσης (sprite `act`)
  hit: number          // χρόνος του τελευταίου δαγκώματος
  frozen: number       // πατήματα που μένουν για να σπάσει ο πάγος (0: όχι παγωμένο)
  pending: number[]    // χρόνοι επιπλέον βολών (ριπή)
  timer: number        // γενικός χρονομετρητής κάρτας (χαλούμι, μπρόκολο)
  gone: boolean
}

export interface Foe {
  id: number
  def: FoeDef
  r: number
  x: number
  hp: number
  mx: number
  boss: boolean
  born: number
  hit: number
  slowUntil: number
  slowF: number
  stunUntil: number
  hop: number
  passes: number       // πόσα φαγητά μπορεί ακόμα να προσπεράσει ή, για το Κρύο Ρεύμα, να αποφύγει αλλάζοντας ράφι (Μύγα 1, Μυρωδιά 1, Ρεύμα 2)
  over: number[]
  fromR: number        // Κρύο Ρεύμα: από ποιο ράφι ήρθε, και πότε (για την κίνηση στην οθόνη)
  shiftT: number
  spew: number
  eat: boolean
  stage: number        // boss «Πράγμα»: 1, 2, 3
  ability: number      // χρονομετρητής ικανότητας (Πάχνη, Χυμένος Χυμός)
  tick: number
  gone: boolean
}

export interface Shot {
  id: number
  kind: string         // sprite του fx atlas
  r: number
  x: number
  y: number
  vx: number
  dmg: number
  pierce: boolean
  returns: boolean
  back: boolean
  minX: number
  maxX: number
  hits: number[]
  from: string         // id κάρτας
  targetId: number
  armorMul: number
  splash: number
  splashR: number
  knock: number
  toStart: boolean
  dead: boolean
}

export interface Cube { id: number; x: number; y: number; to: number; t: number; got: boolean }

export type ZoneKind = 'wet' | 'slippery' | 'peel'
export interface Zone { id: number; kind: ZoneKind; r: number; x0: number; x1: number; until: number; left: number; dmg: number }

export type BattleState = 'play' | 'win' | 'lose'

export type GameEvent =
  | { k: 'place'; x: number; y: number; card: string; unit: number }
  | { k: 'shot'; x: number; y: number; card: string; unit: number }
  | { k: 'hit'; x: number; y: number; fx: string; foe: number }
  | { k: 'die'; x: number; y: number; foe: string }
  | { k: 'boom'; x: number; y: number }
  | { k: 'ice'; x: number; y: number }
  | { k: 'save'; x: number; y: number; r: number; lids: number }
  | { k: 'snap'; x: number; y: number; r: number }
  | { k: 'eaten'; x: number; y: number; card: string }
  | { k: 'spawn'; foe: string; r: number; first: boolean }
  | { k: 'rule'; rule: string }
  | { k: 'door'; phase: 'warn' | 'open' | 'close' }
  | { k: 'freeze'; unit: number }
  | { k: 'thaw'; unit: number }
  | { k: 'crack'; unit: number; left: number }
  | { k: 'control'; x: number; y: number; card: string; tx: number; ty: number }
  | { k: 'win' }
  | { k: 'lose'; why: string }
