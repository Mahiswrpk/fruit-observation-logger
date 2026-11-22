// Shared between EntryScreen (capture — browse raw folders, assign photos,
// fill the form) and ReviewEntry (the Editor — recheck an already-saved
// row's chosen photos + description and correct it). Kept in one place so
// the two screens can never quietly drift onto different option sets for
// the same Excel column.

export const SPOILAGE_OPTIONS = ['', 'fresh', 'mild_decline', 'spoiled', 'severely_spoiled']
export const YN_OPTIONS = ['', 'Y', 'N']

// Fruit-specific, non-destructive ripeness scales — pick once, apply
// identically to every observation (this is what makes the column usable
// as a training feature, and what you'd cite in a methodology section).
export const RIPENESS_STAGES = {
  banana: [ // standard commercial banana colour index (von Loesecke)
    { value: '1-green_hard', label: '1 — Green (hard, unripe)' },
    { value: '2-green_trace_yellow', label: '2 — Green, trace of yellow' },
    { value: '3-more_green_than_yellow', label: '3 — More green than yellow' },
    { value: '4-more_yellow_than_green', label: '4 — More yellow than green' },
    { value: '5-yellow_green_tips', label: '5 — Yellow with green tips' },
    { value: '6-all_yellow', label: '6 — All yellow' },
    { value: '7-yellow_flecked_brown', label: '7 — Yellow flecked with brown (fully ripe/senescent)' },
  ],
  apple: [ // 1/3/5 as specified; 2 and 4 interpolated as transitional steps — flag if not what you meant
    { value: '1-unripe_hard_pale', label: '1 — Unripe (hard, predominantly green/pale)' },
    { value: '2-turning_still_hard', label: '2 — Turning (colour developing, still hard) [interpolated]' },
    { value: '3-ripe_full_color_firm', label: '3 — Ripe (full characteristic colour, firm-but-yields)' },
    { value: '4-past_peak_softening', label: '4 — Past peak, softening [interpolated]' },
    { value: '5-overripe_soft_wrinkled', label: '5 — Overripe/senescent (soft, wrinkling, possible mealiness)' },
  ],
  guava: [ // skin-colour transition, standard in guava postharvest studies
    { value: '1-dark_green_unripe', label: '1 — Dark green (unripe/hard)' },
    { value: '2-light_green_mature', label: '2 — Light green (mature-green)' },
    { value: '3-green_yellow_turning', label: '3 — Green-yellow (turning)' },
    { value: '4-yellow_ripe', label: '4 — Yellow (ripe)' },
    { value: '5-deep_yellow_soft_overripe', label: '5 — Deep yellow, softening (overripe)' },
  ],
}

export const FRESHNESS_GRADE_OPTIONS = ['', 'A', 'B', 'C', 'D']
export const FRESHNESS_GRADE_LEGEND =
  'A = no visible defects, uniform colour, firm as expected  ·  B = minor blemishes/small bruising (<10% surface)  ·  ' +
  'C = noticeable defects (larger bruises, discolouration, early shrivelling), not yet spoiled  ·  ' +
  'D = significant defects (heavy bruising, mould onset, splits)'

export const MODALITIES = ['rgb', 'thermal', 'hsi']
// 4 distinct side shots were actually captured per fruit — numbered only to
// keep them apart, not a claimed fixed rotational reference (a round fruit
// like apple/guava has no consistent "side 1"; only an elongated/oriented
// fruit could anchor that meaningfully).
export const SIDE_VIEWS = ['SIDE1', 'SIDE2', 'SIDE3', 'SIDE4']
export const VIEWS_BY_MODALITY = { rgb: ['TOP', 'BOTTOM', ...SIDE_VIEWS], thermal: ['TOP', 'BOTTOM', ...SIDE_VIEWS], hsi: ['TOP', 'BOTTOM'] }
export const EMPTY_ASSIGNED = () => ({
  rgb: { TOP: null, BOTTOM: null, SIDE1: null, SIDE2: null, SIDE3: null, SIDE4: null },
  thermal: { TOP: null, BOTTOM: null, SIDE1: null, SIDE2: null, SIDE3: null, SIDE4: null },
  hsi: { TOP: null, BOTTOM: null },
})

export function classifyPath(relativePath) {
  const ext = (relativePath.split('.').pop() || '').toLowerCase()
  if (['jpg', 'jpeg', 'png'].includes(ext)) return 'image'
  if (['heic', 'heif'].includes(ext)) return 'heic'
  if (['mp4', 'mov'].includes(ext)) return 'video'
  if (['bil', 'hdr'].includes(ext)) return 'hsi_cube'
  return 'other'
}

// Reads a `<modality>_files` Excel column value (the comma-separated
// `_renamed/...` paths assign_routes.py writes, e.g. "_renamed/APPLE1_RGB_
// DAY5_TOP.jpg, _renamed/APPLE1_RGB_DAY5_SIDE2.jpg") back into
// {view: relativePath} — the view is read off the filename's own `_VIEW.`
// suffix, the same convention that wrote it, never guessed independently.
export function parseFilesColumn(value, views) {
  if (!value) return {}
  const paths = String(value).split(',').map((s) => s.trim()).filter(Boolean)
  const out = {}
  for (const p of paths) {
    const name = (p.split('/').pop() || p).toUpperCase()
    const view = views.find((v) => name.includes(`_${v}.`)) || null
    out[view || name] = p
  }
  return out
}
