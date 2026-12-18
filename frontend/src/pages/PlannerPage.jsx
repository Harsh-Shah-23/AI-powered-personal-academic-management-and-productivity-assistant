import { useState, useEffect } from 'react';
import { format, parseISO, addDays, isSameDay, startOfDay } from 'date-fns';
import { Plus, Trash2, Calendar, Clock, Brain, AlertTriangle, CheckCircle, RotateCcw } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { generatePlan, listStudySessions, createStudySession, updateStudySession, deleteStudySession, listSubjects } from '../api';
import { formatDate, formatTime } from '../api';
import { clsx } from 'clsx';

export function PlannerPage() {
  const [plan, setPlan] = useState(null);
  const [sessions, setSessions] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [showSessionForm, setShowSessionForm] = useState(false);
  const [editingSession, setEditingSession] = useState(null);
  const [selectedDate, setSelectedDate] = useState(new Date());
  const [horizonDays, setHorizonDays] = useState(14);
  const [dailyHours, setDailyHours] = useState(3);
  const [formLoading, setFormLoading] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [sessionsRes, subjectsRes] = await Promise.all([
        listStudySessions(),
        listSubjects(),
      ]);
      setSessions(sessionsRes.sessions || []);
      setSubjects(subjectsRes.subjects || []);
    } catch (err) {
      console.error('Failed to load planner data:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleGeneratePlan = async () => {
    try {
      setGenerating(true);
      const res = await generatePlan({ horizon_days: horizonDays, daily_hours: dailyHours });
      setPlan(res.plan);
      // Reload sessions to include new ones
      const sessionsRes = await listStudySessions();
      setSessions(sessionsRes.sessions || []);
    } catch (err) {
      alert('Failed to generate plan: ' + err.message);
    } finally {
      setGenerating(false);
    }
  };

  const handleCreateSession = async (data) => {
    try {
      setFormLoading(true);
      await createStudySession(data);
      loadData();
      setShowSessionForm(false);
      setEditingSession(null);
    } catch (err) {
      alert('Failed to create session: ' + err.message);
    } finally {
      setFormLoading(false);
    }
  };

  const handleUpdateSession = async (data) => {
    try {
      setFormLoading(true);
      await updateStudySession(editingSession.id, data);
      loadData();
      setShowSessionForm(false);
      setEditingSession(null);
    } catch (err) {
      alert('Failed to update session: ' + err.message);
    } finally {
      setFormLoading(false);
    }
  };

  const handleDeleteSession = async (id) => {
    if (!confirm('Delete this study session?')) return;
    try {
      await deleteStudySession(id);
      loadData();
    } catch (err) {
      alert('Failed to delete session: ' + err.message);
    }
  };

  const handleToggleStatus = async (session) => {
    const newStatus = session.status === 'done' ? 'scheduled' : 'done';
    try {
      await updateStudySession(session.id, { status: newStatus });
      loadData();
    } catch (err) {
      alert('Failed to update session: ' + err.message);
    }
  };

  const getSessionsForDate = (date) => {
    const dateStr = format(date, 'yyyy-MM-dd');
    return sessions.filter(s => s.date === dateStr).sort((a, b) => (a.start_time || '').localeCompare(b.start_time || ''));
  };

  const getWeekDates = () => {
    const start = startOfDay(selectedDate);
    const day = start.getDay(); // 0 = Sunday
    const monday = addDays(start, day === 0 ? -6 : 1 - day);
    return Array.from({ length: 7 }, (_, i) => addDays(monday, i));
  };

  const weekDates = getWeekDates();

  const SessionForm = ({ session, onSubmit, onCancel, loading }) => {
    const [formData, setFormData] = useState({
      subject_id: '',
      date: format(new Date(), 'yyyy-MM-dd'),
      start_time: '09:00',
      end_time: '11:00',
      status: 'scheduled',
      source: 'manual',
      notes: '',
    });

    useEffect(() => {
      if (session) {
        setFormData({
          subject_id: session.subject_id || '',
          date: session.date,
          start_time: session.start_time || '09:00',
          end_time: session.end_time || '11:00',
          status: session.status,
          source: 'manual',
          notes: session.notes || '',
        });
      }
    }, [session]);

    return (
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <label htmlFor="subject_id" className="label">Subject *</label>
          <select id="subject_id" className="select" name="subject_id" defaultValue={formData.subject_id} required>
            <option value="">Select subject</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="date" className="label">Date *</label>
          <input
            id="date"
            type="date"
            className="input"
            defaultValue={formData.date}
            name="date"
            required
          />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label htmlFor="start_time" className="label">Start Time *</label>
            <input
              id="start_time"
              type="time"
              className="input"
              defaultValue={formData.start_time}
              name="start_time"
              required
            />
          </div>
          <div>
            <label htmlFor="end_time" className="label">End Time *</label>
            <input
              id="end_time"
              type="time"
              className="input"
              defaultValue={formData.end_time}
              name="end_time"
              required
            />
          </div>
        </div>
        <div>
          <label htmlFor="status" className="label">Status</label>
          <select id="status" className="select" name="status" defaultValue={formData.status}>
            <option value="scheduled">Scheduled</option>
            <option value="done">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>
        </div>
        <div>
          <label htmlFor="notes" className="label">Notes</label>
          <textarea
            id="notes"
            className="input min-h-[80px]"
            defaultValue={formData.notes}
            name="notes"
            rows={3}
          />
        </div>
        <div className="flex justify-end gap-3 pt-4">
          <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
          <Button type="submit" variant="primary" loading={loading}>
            {session ? 'Update' : 'Create'}
          </Button>
        </div>
      </form>
    );
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="page-header">
          <h1 className="page-title">Study Planner</h1>
          <p className="page-subtitle">Generate and manage your study schedule</p>
        </div>
        <div className="animate-pulse space-y-4">
          <Card><CardBody><div className="h-20 bg-muted/50 rounded" /></CardBody></Card>
          <Card><CardBody><div className="h-64 bg-muted/50 rounded" /></CardBody></Card>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Study Planner</h1>
          <p className="page-subtitle">Generate AI-powered study plans and manage sessions</p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <label className="text-sm text-muted">Horizon</label>
            <select
              className="select w-24"
              value={horizonDays}
              onChange={(e) => setHorizonDays(Number(e.target.value))}
            >
              <option value={7}>7 days</option>
              <option value={14}>14 days</option>
              <option value={21}>21 days</option>
              <option value={30}>30 days</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <label className="text-sm text-muted">Daily hrs</label>
            <select
              className="select w-24"
              value={dailyHours}
              onChange={(e) => setDailyHours(Number(e.target.value))}
            >
              <option value={1}>1h</option>
              <option value={2}>2h</option>
              <option value={3}>3h</option>
              <option value={4}>4h</option>
              <option value={5}>5h</option>
            </select>
          </div>
          <Button variant="primary" onClick={handleGeneratePlan} loading={generating}>
            <Brain className="h-4 w-4" />
            Generate Plan
          </Button>
          <Button variant="outline" onClick={() => { setEditingSession(null); setSelectedDate(new Date()); setShowSessionForm(true); }}>
            <Plus className="h-4 w-4" />
            Add Session
          </Button>
        </div>
      </div>

      {/* Plan Info */}
      {plan && (
        <Card className="bg-primary-light/50 border-primary/20">
          <CardBody className="py-3">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <Brain className="h-5 w-5 text-primary" />
                <div>
                  <p className="font-medium text-text">Study Plan Generated</p>
                  <p className="text-sm text-muted">
                    {plan.sessions?.length || 0} sessions over {plan.horizon_days} days • Created {formatDate(plan.created_at)}
                  </p>
                </div>
              </div>
              {plan.warnings && plan.warnings.length > 0 && (
                <div className="flex items-center gap-2 text-warning">
                  <AlertTriangle className="h-5 w-5" />
                  <span className="text-sm">{plan.warnings.length} warning(s)</span>
                </div>
              )}
            </div>
          </CardBody>
        </Card>
      )}

      {/* Weekly View */}
      <Card>
        <CardBody className="p-0">
          {/* Week Navigation */}
          <div className="flex items-center justify-between p-4 border-b border-border">
            <Button variant="ghost" size="sm" onClick={() => setSelectedDate(addDays(selectedDate, -7))}>
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <h3 className="font-semibold text-text">
              {format(weekDates[0], 'MMM d')} – {format(weekDates[6], 'MMM d, yyyy')}
            </h3>
            <Button variant="ghost" size="sm" onClick={() => setSelectedDate(addDays(selectedDate, 7))}>
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>

          {/* Week Grid */}
          <div className="grid grid-cols-7">
            {weekDates.map((date) => {
              const daySessions = getSessionsForDate(date);
              const isToday = isSameDay(date, new Date());

              return (
                <div
                  key={date.toISOString()}
                  className={clsx(
                    'border-r border-b border-border min-h-[200px] p-2',
                    'flex flex-col',
                    isToday && 'bg-primary-light/50',
                    'hover:bg-muted/30 transition-colors'
                  )}
                  style={{ borderRight: weekDates.indexOf(date) === 6 ? 'none' : undefined }}
                >
                  <div className={clsx('font-medium text-sm', isToday && 'text-primary')}>
                    {format(date, 'EEE d')}
                    {isToday && <span className="ml-1 badge badge-primary text-xs">Today</span>}
                  </div>
                  <div className="flex-1 overflow-y-auto space-y-1 mt-1">
                    {daySessions.length === 0 ? (
                      <div className="text-xs text-muted/50 text-center py-8">
                        No sessions
                      </div>
                    ) : (
                      daySessions.map((session) => (
                        <div
                          key={session.id}
                          className={clsx(
                            'p-2 rounded-lg text-xs cursor-pointer hover:opacity-80 transition-opacity',
                            session.source === 'ai' ? 'bg-primary/10 border border-primary/20' : 'bg-surface border border-border',
                            session.status === 'done' && 'opacity-60 bg-success/10 border-success/20',
                            session.status === 'cancelled' && 'opacity-40 bg-muted/50'
                          )}
                          onClick={() => { setEditingSession(session); setShowSessionForm(true); }}
                        >
                          <div className="flex items-center justify-between mb-1">
                            <span className="font-medium truncate">{session.subject_name || 'Unknown'}</span>
                            <span className={clsx(
                              'badge text-xs',
                              session.status === 'done' && 'badge-success',
                              session.status === 'scheduled' && 'badge-primary',
                              session.status === 'cancelled' && 'badge-muted'
                            )}>
                              {session.status}
                            </span>
                          </div>
                          <div className="flex items-center gap-1 text-muted/70">
                            <Clock className="h-3 w-3" />
                            <span>{formatTime(session.start_time)} – {formatTime(session.end_time)}</span>
                          </div>
                          {session.source === 'ai' && (
                            <div className="flex items-center gap-1 text-primary/70 mt-1">
                              <Brain className="h-2.5 w-2.5" />
                              <span className="text-xs">AI suggested</span>
                            </div>
                          )}
                        </div>
                      ))
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      className="w-full mt-1 text-xs"
                      onClick={() => { setEditingSession(null); setSelectedDate(date); setShowSessionForm(true); }}
                    >
                      <Plus className="h-3 w-3" />
                      Add session
                    </Button>
                  </div>
                </div>
              );
            })}
          </div>
        </CardBody>
      </Card>

      {/* Session Form Modal */}
      {(showSessionForm || editingSession) && (
        <Modal
          isOpen={true}
          onClose={() => { setShowSessionForm(false); setEditingSession(null); }}
          title={editingSession ? 'Edit Session' : 'Add Study Session'}
        >
          <SessionForm
            session={editingSession}
            onSubmit={editingSession ? handleUpdateSession : handleCreateSession}
            onCancel={() => { setShowSessionForm(false); setEditingSession(null); }}
            loading={formLoading}
          />
        </Modal>
      )}

      {/* All Sessions List */}
      <Card>
        <CardBody>
          <h3 className="font-semibold text-text mb-4">All Sessions</h3>
          {sessions.length === 0 ? (
            <div className="empty-state py-8">
              <Calendar className="h-10 w-10 text-muted/50" />
              <p className="empty-state-title">No study sessions</p>
              <p className="empty-state-description">Generate a plan or add sessions manually</p>
            </div>
          ) : (
            <div className="space-y-2 max-h-96 overflow-y-auto">
              {sessions
                .sort((a, b) => new Date(a.date) - new Date(b.date) || (a.start_time || '').localeCompare(b.start_time || ''))
                .map((session) => (
                  <div
                    key={session.id}
                    className="flex items-center gap-3 p-3 bg-muted/30 rounded-lg hover:bg-muted/50"
                  >
                    <Button
                      variant="ghost"
                      size="sm"
                      className={clsx(
                        'p-2 rounded-lg',
                        session.status === 'done' && 'text-success',
                        session.status === 'scheduled' && 'text-primary',
                        session.status === 'cancelled' && 'text-muted'
                      )}
                      onClick={() => handleToggleStatus(session)}
                    >
                      {session.status === 'done' ? <CheckCircle className="h-5 w-5" /> : <XCircle className="h-5 w-5" />}
                    </Button>
                    <div className="flex-1 min-w-0">
                      <p className={clsx('font-medium truncate', session.status === 'done' && 'line-through text-muted')}>
                        {session.subject_name || 'Unknown Subject'}
                      </p>
                      <p className="text-sm text-muted">
                        {formatDate(session.date)} • {formatTime(session.start_time)} – {formatTime(session.end_time)}
                        {session.source === 'ai' && ' • AI generated'}
                      </p>
                    </div>
                    <span className={clsx('badge', session.source === 'ai' && 'badge-primary', session.source === 'manual' && 'badge-secondary')}>
                      {session.source}
                    </span>
                    <Button variant="ghost" size="sm" onClick={() => { setEditingSession(session); setShowSessionForm(true); }}>
                      <Edit className="h-4 w-4" />
                    </Button>
                    <Button variant="ghost" size="sm" className="text-danger hover:bg-red-50" onClick={() => handleDeleteSession(session.id)}>
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                ))
            }
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}

// Need imports
import { ChevronLeft, ChevronRight, Edit, XCircle } from 'lucide-react';