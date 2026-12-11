const PREFIX = 'ga.';

export function storageKey(key) {
  return PREFIX + String(key);
}

export function load(key, fallback = null) {
  try {
    const raw = localStorage.getItem(storageKey(key));
    if (raw === null || raw === undefined) return fallback;
    return JSON.parse(raw);
  } catch (err) {
    return fallback;
  }
}

export function save(key, value) {
  try {
    localStorage.setItem(storageKey(key), JSON.stringify(value));
    return true;
  } catch (err) {
    return false;
  }
}

export function remove(key) {
  try {
    localStorage.removeItem(storageKey(key));
  } catch (err) {
    return;
  }
}

export function loadProgress() {
  const p = load('progress', {});
  if (p && typeof p === 'object' && !Array.isArray(p)) return p;
  return {};
}

export function markLessonDone(lessonId, done = true) {
  const progress = loadProgress();
  if (done) progress[lessonId] = true;
  else delete progress[lessonId];
  save('progress', progress);
  return progress;
}
