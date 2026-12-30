// Γέφυρα DevPanel → μάχη (μόνο ανάπτυξη). Μικρό reactive αντικείμενο, ώστε το DevPanel (κύριο chunk) να μη φορτώνει
// τη μηχανή του παιχνιδιού. Η BattleView ακούει το `seq` και εκτελεί την τελευταία εντολή.
import { reactive } from 'vue'

export type GameDevCommand = 'win' | 'lose' | ''
export const gameDev = reactive({ speed: 1, command: '' as GameDevCommand, seq: 0 })

export function devCommand(c: GameDevCommand): void {
  gameDev.command = c
  gameDev.seq++
}
