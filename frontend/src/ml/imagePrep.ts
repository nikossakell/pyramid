/**
 * Προετοιμασία φωτογραφίας στον browser (DPIA): από το video της κάμερας σε JPEG με μεγαλύτερη πλευρά ≤ 448 px και
 * ≤ 1 MB, μέσω canvas (άρα χωρίς EXIF / θέση). Το αποτέλεσμα είναι Blob ΜΟΝΟ στη μνήμη: ποτέ σε localStorage,
 * IndexedDB, Cache ή ουρά. Ένα παγωμένο καρέ → ένα τετράγωνο canvas: αυτό ελέγχει το food gate (foodGate.ts) και,
 * αν περάσει, αυτό ακριβώς γίνεται JPEG.
 */
export const MAX_EDGE_PX = 448
export const MAX_BYTES = 1_048_576

function toBlob(canvas: HTMLCanvasElement, quality: number): Promise<Blob> {
  return new Promise((resolve, reject) => canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('encode'))), 'image/jpeg', quality))
}

/** Παγωμένο καρέ από <video> (ή, στο desktop, αρχείο εικόνας) → τετράγωνο canvas ≤ 448 px, κομμένο στο κέντρο
 * (το πλαίσιο πιάτου του S06). Το αρχείο αποκωδικοποιείται με τον προσανατολισμό του EXIF και ξαναγράφεται από το canvas,
 * άρα και εδώ χωρίς EXIF / θέση. */
export async function captureSquare(source: HTMLVideoElement | Blob): Promise<HTMLCanvasElement> {
  const frame = await createImageBitmap(source)
  try {
    const side = Math.min(frame.width, frame.height)
    if (!side) throw new Error('no_frame')
    const out = Math.min(MAX_EDGE_PX, side)
    const canvas = document.createElement('canvas')
    canvas.width = out
    canvas.height = out
    const ctx = canvas.getContext('2d')
    if (!ctx) throw new Error('canvas')
    ctx.imageSmoothingQuality = 'high'                       // Απόφαση 13: με 'low' η σμίκρυνση ~1280→448 κάνει aliasing
    ctx.drawImage(frame, (frame.width - side) / 2, (frame.height - side) / 2, side, side, 0, 0, out, out)
    return canvas
  } finally {
    frame.close()
  }
}

/** Μηδενίζει το canvas (ελευθερώνει το bitmap). */
export function releaseCanvas(canvas: HTMLCanvasElement): void {
  canvas.width = 0
  canvas.height = 0
}

/** Το ΙΔΙΟ τετράγωνο που ελέγχθηκε → JPEG Blob. */
export async function encodeSquare(canvas: HTMLCanvasElement): Promise<Blob> {
  let quality = 0.85
  let blob = await toBlob(canvas, quality)
  while (blob.size > MAX_BYTES && quality > 0.4) {           // πρακτικά δεν συμβαίνει στα 448 px
    quality -= 0.15
    blob = await toBlob(canvas, quality)
  }
  return blob
}

/** Μέση φωτεινότητα (0–255) ενός μικρού δείγματος του καρέ, για την ήπια υπόδειξη «Λίγο σκοτεινά» (S06γ). */
export function frameBrightness(video: HTMLVideoElement, sample: HTMLCanvasElement): number | null {
  if (!video.videoWidth) return null
  sample.width = 16
  sample.height = 16
  const ctx = sample.getContext('2d', { willReadFrequently: true })
  if (!ctx) return null
  ctx.drawImage(video, 0, 0, 16, 16)
  const d = ctx.getImageData(0, 0, 16, 16).data
  let sum = 0
  for (let i = 0; i < d.length; i += 4) sum += (d[i] * 299 + d[i + 1] * 587 + d[i + 2] * 114) / 1000
  return sum / (d.length / 4)
}
