// Για δοκιμές mount σε jsdom (`// @vitest-environment jsdom`): ό,τι λείπει από το jsdom και το χρειάζεται η εφαρμογή.
// matchMedia: το useBreakpoint και το θέμα στο ui store. Προεπιλογή: compact, φωτεινό θέμα, χωρίς reduced motion.
export function installDom(matches: (query: string) => boolean = () => false): void {
  window.matchMedia = (query: string) => ({
    matches: matches(query), media: query, onchange: null,
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }) as MediaQueryList
}
