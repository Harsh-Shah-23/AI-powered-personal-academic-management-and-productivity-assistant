const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: 'Request failed' }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }

  if (res.status === 204) return null;
  return res.json();
}

// --- Health & Meta ---
export const health = () => request('/health');
export const meta = () => request('/meta');

// --- Subjects ---
export const listSubjects = () => request('/subjects');
export const createSubject = (data) => request('/subjects', { method: 'POST', body: JSON.stringify(data) });
export const updateSubject = (id, data) => request(`/subjects/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
export const deleteSubject = (id) => request(`/subjects/${id}`, { method: 'DELETE' });

// --- Syllabus ---
export const listSyllabus = (subjectId) => request(`/subjects/${subjectId}/syllabus`);
export const createSyllabusItem = (subjectId, data) => request(`/subjects/${subjectId}/syllabus`, { method: 'POST', body: JSON.stringify(data) });
export const updateSyllabusItem = (id, data) => request(`/syllabus/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
export const deleteSyllabusItem = (id) => request(`/syllabus/${id}`, { method: 'DELETE' });

// --- Timetable ---
export const listTimetable = () => request('/timetable');
export const createTimetable = (data) => request('/timetable', { method: 'POST', body: JSON.stringify(data) });
export const deleteTimetable = (id) => request(`/timetable/${id}`, { method: 'DELETE' });

// --- Assignments ---
export const listAssignments = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/assignments${qs ? '?' + qs : ''}`);
};
export const createAssignment = (data) => request('/assignments', { method: 'POST', body: JSON.stringify(data) });
export const updateAssignment = (id, data) => request(`/assignments/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
export const deleteAssignment = (id) => request(`/assignments/${id}`, { method: 'DELETE' });

// --- Exams ---
export const listExams = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/exams${qs ? '?' + qs : ''}`);
};
export const createExam = (data) => request('/exams', { method: 'POST', body: JSON.stringify(data) });
export const updateExam = (id, data) => request(`/exams/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
export const deleteExam = (id) => request(`/exams/${id}`, { method: 'DELETE' });

// --- Marks ---
export const listMarks = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/marks${qs ? '?' + qs : ''}`);
};
export const createMark = (data) => request('/marks', { method: 'POST', body: JSON.stringify(data) });
export const deleteMark = (id) => request(`/marks/${id}`, { method: 'DELETE' });

// --- Study Sessions ---
export const listStudySessions = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/study-sessions${qs ? '?' + qs : ''}`);
};
export const createStudySession = (data) => request('/study-sessions', { method: 'POST', body: JSON.stringify(data) });
export const updateStudySession = (id, data) => request(`/study-sessions/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
export const deleteStudySession = (id) => request(`/study-sessions/${id}`, { method: 'DELETE' });

// --- Events ---
export const listEvents = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/events${qs ? '?' + qs : ''}`);
};
export const createEvent = (data) => request('/events', { method: 'POST', body: JSON.stringify(data) });
export const updateEvent = (id, data) => request(`/events/${id}`, { method: 'PATCH', body: JSON.stringify(data) });
export const deleteEvent = (id) => request(`/events/${id}`, { method: 'DELETE' });

// --- Analytics ---
export const analyticsSummary = () => request('/analytics/summary');
export const subjectPerformance = (subjectId) => request(`/analytics/subjects/${subjectId}/performance`);
export const marksRequired = (subjectId, target) => request(`/analytics/subjects/${subjectId}/marks-required?target=${target}`);
export const upcoming = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/analytics/upcoming${qs ? '?' + qs : ''}`);
};
export const studyWorkload = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/analytics/study-workload${qs ? '?' + qs : ''}`);
};
export const marksTrend = (params = {}) => {
  const qs = new URLSearchParams(params).toString();
  return request(`/analytics/marks-trend${qs ? '?' + qs : ''}`);
};

// --- Planner ---
export const generatePlan = (data) => request('/planner/generate', { method: 'POST', body: JSON.stringify(data) });

// --- Import ---
export const importFile = (file) => {
  const form = new FormData();
  form.append('file', file);
  return fetch(`${API_BASE}/import`, { method: 'POST', body: form }).then(r => {
    if (!r.ok) throw new Error('Import failed');
    return r.json();
  });
};

// --- Chat ---
export const chat = (message) => request('/chat', { method: 'POST', body: JSON.stringify({ message }) });

// --- Settings ---
export const getSettings = () => request('/settings');
export const updateSettings = (data) => request('/settings', { method: 'PATCH', body: JSON.stringify(data) });
export const testLLM = (data) => request('/llm/test', { method: 'POST', body: JSON.stringify(data) });
export const exportData = () => fetch(`${API_BASE}/export`).then(r => r.blob());
export const importData = (file) => {
  const form = new FormData();
  form.append('file', file);
  return fetch(`${API_BASE}/import-data`, { method: 'POST', body: form }).then(r => {
    if (!r.ok) throw new Error('Import failed');
    return r.json();
  });
};
export const clearAllData = () => request('/clear-all-data', { method: 'POST' });

// --- Helpers ---
export const todayISO = () => new Date().toISOString().split('T')[0];
export const formatDate = (iso) => new Date(iso).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' });
export const formatTime = (time) => time?.slice(0, 5) || '';
export const parseTime = (time) => time?.slice(0, 5) || '00:00';