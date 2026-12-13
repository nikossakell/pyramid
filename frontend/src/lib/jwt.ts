/** Το `sub` (ψευδώνυμο id συμμετέχοντα) από το JWT, ΧΩΡΙΣ επαλήθευση: μόνο για να ξέρει η συσκευή σε ποιον ανήκει η
 *  ουρά offline. Την υπογραφή την ελέγχει πάντα ο server. null αν το token δεν διαβάζεται. */
export function subjectOf(token: string | null): string | null {
  const part = token?.split('.')[1]
  if (!part) return null
  try {
    const json = atob(part.replace(/-/g, '+').replace(/_/g, '/').padEnd(Math.ceil(part.length / 4) * 4, '='))
    const sub = (JSON.parse(json) as { sub?: unknown }).sub
    return typeof sub === 'string' && sub ? sub : null
  } catch {
    return null
  }
}
