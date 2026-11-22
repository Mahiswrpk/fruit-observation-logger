const BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, options)
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = body.detail || JSON.stringify(body)
    } catch {
      // response body wasn't JSON; keep statusText
    }
    throw new Error(`${res.status} ${detail}`)
  }
  const contentType = res.headers.get('content-type') || ''
  if (contentType.includes('application/json')) return res.json()
  return res
}

function qs(params = {}) {
  const usable = Object.fromEntries(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''))
  const s = new URLSearchParams(usable).toString()
  return s ? `?${s}` : ''
}

export const api = {
  health: () => request('/health'),

  getConfig: () => request('/config'),
  updateConfig: (changes) =>
    request('/config', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(changes) }),
  probePath: (path) => request(`/config/probe${qs({ path })}`),

  listFruits: (sessionDate) => request(`/fruits${qs({ session_date: sessionDate })}`),

  sessionGrid: (sessionDate) => request(`/sessions/${sessionDate}`),
  calendarSummary: () => request('/sessions/calendar/summary'),
  bulkSet: (sessionDate, fields) =>
    request(`/sessions/${sessionDate}/bulk-set`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ fields }) }),

  sessionFolders: (sessionDate, fruitType) =>
    request(`/browse/session-folders${qs({ session_date: sessionDate, fruit_type: fruitType })}`),
  browseTree: (modality, path) => request(`/browse/tree${qs({ modality, path })}`),
  previewUrl: (modality, path) => `${BASE}/browse/preview${qs({ modality, path })}`,
  assignFile: (payload) =>
    request('/browse/assign', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }),
  unassignFile: (payload) =>
    request('/browse/unassign', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }),
  // Rehydrates which views were already assigned in a previous session, by
  // checking on disk for the deterministic _renamed/... filename each view
  // would have — otherwise reopening a finished fruit shows every view as
  // empty again.
  listAssigned: (fruitType, speciesIndex, storageDay) =>
    request(`/browse/assigned${qs({ fruit_type: fruitType, species_index: speciesIndex, storage_day: storageDay })}`),

  sensorMatch: (sessionDate, targetTime) => request(`/sensor/match${qs({ session_date: sessionDate, target_time: targetTime })}`),

  getObservation: (sessionDate, fruitId) => request(`/observations/${sessionDate}/${fruitId}`),
  saveObservation: (sessionDate, fruitId, observation, chosenPhotoPaths) =>
    request(`/observations/${sessionDate}/${fruitId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ observation, chosen_photo_paths: chosenPhotoPaths || {} }),
    }),

  schema: () => request('/schema/observation'),

  exportDays: () => request('/exports/days'),

  datasetRows: () => request('/dataset/rows'),
}
