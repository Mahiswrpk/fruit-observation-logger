export function todayIso(date = new Date()) {
  return date.toISOString().slice(0, 10)
}
