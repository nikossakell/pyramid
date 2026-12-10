/* PYRAMID concepts · one sample week for the desktop history views (synthetic data, same in all three directions).
   Today is Friday; Thursday has no log (neutral); Saturday and Sunday are still ahead. */
const WEEK = [
  { d: 'Δευτέρα', s: 'Δευ', done: true, groups: ['legumes', 'grains', 'veg', 'eggs'], meals: [
    { m: 'Μεσημεριανό', f: 'Φακές, ψωμί, σαλάτα', k: ['lentils', 'bread', 'salad'], sel: true },
    { m: 'Βραδινό', f: 'Ομελέτα, ντομάτα', k: ['omelette', 'tomato'] } ] },
  { d: 'Τρίτη', s: 'Τρι', groups: ['grains', 'dairy', 'fruit', 'veg', 'meat'], meals: [
    { m: 'Πρωινό', f: 'Γάλα, δημητριακά, μπανάνα', k: ['milk', 'banana'] },
    { m: 'Δεκατιανό', f: 'Τοστ με τυρί', k: ['toast'] },
    { m: 'Μεσημεριανό', f: 'Μουσακάς, γιαούρτι', k: ['moussaka', 'yogurt'] } ] },
  { d: 'Τετάρτη', s: 'Τετ', groups: ['dairy', 'fruit', 'fish'], meals: [
    { m: 'Πρωινό', f: 'Γιαούρτι, μπανάνα', k: ['yogurt', 'banana'] },
    { m: 'Βραδινό', f: 'Σαρδέλες, πατάτες φούρνου', k: ['sardine', 'potatoes'] } ] },
  { d: 'Πέμπτη', s: 'Πεμ', empty: true, groups: [], meals: [] },
  { d: 'Παρασκευή', s: 'Παρ', today: true, groups: ['grains', 'dairy', 'fruit'], meals: [
    { m: 'Πρωινό', f: 'Τοστ με τυρί, πορτοκάλι', k: ['toast', 'orange'] } ] },
  { d: 'Σάββατο', s: 'Σαβ', future: true, groups: [], meals: [] },
  { d: 'Κυριακή', s: 'Κυρ', future: true, groups: [], meals: [] }
];
const NAV_ITEMS = [['today', 'today', 'Σήμερα'], ['history', 'history', 'Ιστορικό'], ['chat', 'chat', 'Βοηθός'], ['cards', 'cards', 'Κάρτες']];
