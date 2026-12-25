<script setup lang="ts">
// Το πακέτο: σακουλάκι αποθήκευσης τροφίμων με φερμουάρ. Μέσα, πίσω από το θαμπό πλαστικό, αχνοφαίνονται φαγητά. ΔΕΝ είναι κάρτες
// του παιχνιδιού (καρότο, αχλάδι, σταφύλι, ψωμί), ώστε το κλειστό σακουλάκι να μην υπόσχεται κάρτα που μπορεί να μην έχει.
// Ανοίγει (open) με το φερμουάρ. Ζωγραφισμένο εδώ, όχι στο src/game/assets. Μόνο transform / opacity στις κινήσεις.
withDefaults(defineProps<{ open?: boolean; empty?: boolean; shake?: boolean }>(), { open: false, empty: false, shake: false })

const BAG = 'M17 52C13 110 11 190 15 254Q17 275 38 277Q110 283 182 277Q203 275 205 254C209 190 207 110 203 52Z'
</script>

<template>
  <span class="wrap" :class="{ 'wrap--open': open, 'wrap--empty': empty, 'wrap--shake': shake }" aria-hidden="true">
    <svg viewBox="0 0 220 290" class="svg" stroke-linecap="round" stroke-linejoin="round">
      <path d="M17 54V27Q17 14 30 14H190Q203 14 203 27V54Z" fill="#b5d5ec" stroke="#0b1230" stroke-width="5" />
      <path d="M36 27H122" stroke="#fff" stroke-width="5" opacity="0.75" />
      <path :d="BAG" fill="#c6e1f4" />
      <g class="food" stroke="#0b1230" stroke-width="4.5">
        <g transform="translate(66 142) rotate(-16)">
          <path d="M-29 -20Q-31 -39 -15 -40Q0 -49 15 -40Q31 -39 29 -20Q26 -14 26 -8V30Q26 37 19 37H-19Q-26 37 -26 30V-8Q-26 -14 -29 -20Z" fill="#e0a75c" />
          <path d="M-18 -19Q-18 -29 -9 -29Q0 -35 9 -29Q18 -29 18 -19Q16 -13 16 -7V26H-16V-7Q-16 -13 -18 -19Z" fill="#fbe3b4" stroke="none" />
        </g>
        <g transform="translate(149 136) rotate(12)">
          <path d="M0 -46Q-3 -56 5 -63" fill="none" />
          <path d="M3 -53Q14 -66 27 -58Q18 -44 3 -53Z" fill="#4e9a45" />
          <path d="M0 -46C15 -46 13 -25 19 -14C35 8 22 36 0 36C-22 36 -35 8 -19 -14C-13 -25 -15 -46 0 -46Z" fill="#a9c944" />
        </g>
        <g transform="translate(62 222) rotate(66)">
          <path d="M-6 -38Q-19 -54 -12 -62Q-1 -58 0 -42Q4 -60 14 -60Q18 -50 6 -38Z" fill="#4e9a45" />
          <path d="M0 -42Q20 -42 17 -20Q12 16 0 38Q-12 16 -17 -20Q-20 -42 0 -42Z" fill="#f0852b" />
          <path d="M-15 -18H-4M14 -6H4M-10 8H-2" fill="none" stroke="#b85a12" stroke-width="3.5" />
        </g>
        <g transform="translate(146 222)" fill="#8a4fb0">
          <path d="M2 -28Q2 -40 12 -44" fill="none" />
          <circle cx="-19" cy="-16" r="13" /><circle cx="19" cy="-14" r="13" /><circle cx="0" cy="-20" r="13" /><circle cx="-10" cy="4" r="13" /><circle cx="11" cy="5" r="13" /><circle cx="1" cy="25" r="13" />
        </g>
      </g>
      <!-- το θαμπό πλαστικό μπροστά από τα φαγητά -->
      <path :d="BAG" fill="#d9ecf9" :opacity="empty ? 0.35 : 0.58" />
      <path d="M36 92C31 140 31 190 34 236" stroke="#fff" stroke-width="9" fill="none" opacity="0.9" />
      <path d="M52 92C49 116 48 134 48 150" stroke="#fff" stroke-width="6" fill="none" opacity="0.75" />
      <path d="M186 226Q186 250 170 256M118 262Q134 264 148 261" stroke="#8fb6d3" stroke-width="4" fill="none" />
      <path v-if="empty" d="M88 246l5 -3M112 252l6 1M131 243l4 3" stroke="#9c7a4a" stroke-width="5" />
      <path :d="BAG" fill="none" stroke="#0b1230" stroke-width="5" />
      <!-- φερμουάρ: κλειστό, ή ανοιχτό στόμιο -->
      <g class="zip">
        <path d="M17 54H203" stroke="#0b1230" stroke-width="16" stroke-linecap="butt" />
        <path d="M19 54H201" stroke="#3f7be0" stroke-width="7" stroke-linecap="butt" />
      </g>
      <g class="mouth">
        <ellipse cx="110" cy="54" rx="93" ry="15" fill="#16235a" stroke="#0b1230" stroke-width="5" />
        <path d="M22 58Q110 82 198 58" stroke="#3f7be0" stroke-width="5" fill="none" />
      </g>
      <g class="slider">
        <rect x="170" y="41" width="28" height="26" rx="7" fill="#fff" stroke="#0b1230" stroke-width="5" />
        <path d="M180 49V59M188 49V59" stroke="#0b1230" stroke-width="3" />
      </g>
    </svg>
  </span>
</template>

<style scoped>
.wrap { position: relative; display: block; width: 100%; aspect-ratio: 220 / 290; }
.svg { width: 100%; height: 100%; display: block; overflow: visible; }
.mouth { opacity: 0; transform: scaleY(0.2); transform-box: fill-box; transform-origin: 50% 50%; }
.slider { transition: transform 380ms cubic-bezier(0.77, 0, 0.175, 1); }
.mouth { transition: transform 260ms cubic-bezier(0.23, 1, 0.32, 1) 340ms, opacity 120ms ease 340ms; }
.zip { transition: opacity 120ms ease 340ms; }
.wrap--open .slider { transform: translateX(-148px); }
.wrap--open .mouth { opacity: 1; transform: none; }
.wrap--open .zip { opacity: 0; }
.food { transition: opacity 200ms ease; }
.wrap--empty .food { opacity: 0; }
.wrap--shake { animation: shake 420ms ease-in-out 380ms; }
@keyframes shake { 0%, 100% { transform: rotate(0); } 25% { transform: rotate(-3deg); } 50% { transform: rotate(3deg); } 75% { transform: rotate(-2deg); } }
[data-motion='reduce'] .wrap--shake { animation: none; }
[data-motion='reduce'] .slider, [data-motion='reduce'] .mouth, [data-motion='reduce'] .zip, [data-motion='reduce'] .food { transition: none; }
@media (prefers-reduced-motion: reduce) { .wrap--shake { animation: none; } .slider, .mouth, .zip, .food { transition: none; } }
</style>
