import { useState, useEffect } from 'react';
import { format, parseISO } from 'date-fns';
import { Plus, Search, Filter } from 'lucide-react';
import { Calendar as CalendarComponent, CalendarEventForm } from '../components/calendar/Calendar';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { listEvents, createEvent, updateEvent, deleteEvent, listSubjects } from '../api';
import { formatDate, formatTime } from '../api';

export function CalendarPage() {
  const [events, setEvents] = useState([]);
  const [subjects, setSubjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedDate, setSelectedDate] = useState(null);
  const [selectedEvent, setSelectedEvent] = useState(null);
  const [showEventForm, setShowEventForm] = useState(false);
  const [editingEvent, setEditingEvent] = useState(null);
  const [formLoading, setFormLoading] = useState(false);
  const [filterType, setFilterType] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [eventsRes, subjectsRes] = await Promise.all([
        listEvents(),
        listSubjects(),
      ]);
      setEvents(eventsRes.events || []);
      setSubjects(subjectsRes.subjects || []);
    } catch (err) {
      console.error('Failed to load calendar data:', err);
    } finally {
      setLoading(false);
    }
  };

  const filteredEvents = events.filter((event) => {
    if (filterType !== 'all' && event.type !== filterType) return false;
    if (searchQuery && !event.title.toLowerCase().includes(searchQuery.toLowerCase())) return false;
    return true;
  });

  const handleCreateEvent = async (data) => {
    try {
      setFormLoading(true);
      await createEvent(data);
      loadData();
      setShowEventForm(false);
      setEditingEvent(null);
    } catch (err) {
      alert('Failed to create event: ' + err.message);
    } finally {
      setFormLoading(false);
    }
  };

  const handleUpdateEvent = async (data) => {
    try {
      setFormLoading(true);
      await updateEvent(editingEvent.id, data);
      loadData();
      setShowEventForm(false);
      setEditingEvent(null);
    } catch (err) {
      alert('Failed to update event: ' + err.message);
    } finally {
      setFormLoading(false);
    }
  };

  const handleDeleteEvent = async (id) => {
    if (!confirm('Are you sure you want to delete this event?')) return;
    try {
      await deleteEvent(id);
      loadData();
      setSelectedEvent(null);
    } catch (err) {
      alert('Failed to delete event: ' + err.message);
    }
  };

  const handleDateClick = (date) => {
    setSelectedDate(date);
    if (!editingEvent) {
      setEditingEvent(null);
      setShowEventForm(true);
    }
  };

  const handleEventClick = (event) => {
    setSelectedEvent(event);
  };

  const openCreateForm = () => {
    setEditingEvent(null);
    setSelectedDate(new Date());
    setShowEventForm(true);
  };

  const openEditForm = (event) => {
    setEditingEvent(event);
    setSelectedDate(parseISO(event.date));
    setShowEventForm(true);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Calendar</h1>
          <p className="page-subtitle">Manage your academic schedule and events</p>
        </div>
        <Button variant="primary" onClick={openCreateForm}>
          <Plus className="h-4 w-4" />
          Add Event
        </Button>
      </div>

      {/* Filters */}
      <Card>
        <CardBody className="p-4">
          <div className="flex flex-col sm:flex-row gap-4">
            <div className="relative flex-1">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted" />
              <input
                type="text"
                placeholder="Search events..."
                className="input pl-10"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            <select
              className="select w-full sm:w-40"
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
            >
              <option value="all">All Types</option>
              <option value="class">Classes</option>
              <option value="exam">Exams</option>
              <option value="assignment">Assignments</option>
              <option value="study">Study Sessions</option>
              <option value="private">Private</option>
              <option value="other">Other</option>
            </select>
          </div>
        </CardBody>
      </Card>

      {/* Calendar & Event List */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Calendar */}
        <div className="lg:col-span-2">
          <Card>
            <CardBody className="p-0">
              {loading ? (
                <div className="h-[600px] flex items-center justify-center">
                  <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary" />
                </div>
              ) : (
                <CalendarComponent
                  events={filteredEvents}
                  selectedDate={selectedDate}
                  onDateClick={handleDateClick}
                  onEventClick={handleEventClick}
                />
              )}
            </CardBody>
          </Card>
        </div>

        {/* Event List / Details */}
        <div className="space-y-4">
          <Card>
            <CardBody className="p-0">
              <div className="card-header">
                <h3 className="font-semibold text-text">
                  {selectedDate ? `Events on ${formatDate(selectedDate)}` : 'Upcoming Events'}
                </h3>
              </div>
              <div className="divide-y divide-border max-h-[500px] overflow-y-auto">
                {loading ? (
                  <div className="p-8 text-center">
                    <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-primary mx-auto" />
                  </div>
                ) : filteredEvents.length === 0 ? (
                  <div className="empty-state p-8">
                    <Calendar className="h-12 w-12 text-muted/50" />
                    <p className="empty-state-title">No events</p>
                    <p className="empty-state-description">
                      {selectedDate ? 'Click a date to add an event' : 'Create your first event to get started'}
                    </p>
                  </div>
                ) : (
                  filteredEvents
                    .sort((a, b) => new Date(a.date) - new Date(b.date) || (a.start_time || '').localeCompare(b.start_time || ''))
                    .map((event) => (
                      <div
                        key={event.id}
                        className="flex items-start gap-3 p-4 hover:bg-muted/30 cursor-pointer"
                        onClick={() => handleEventClick(event)}
                      >
                        <div className={clsx(
                          'flex items-center justify-center w-10 h-10 rounded-lg flex-shrink-0',
                          event.type === 'exam' && 'bg-danger/20 text-danger',
                          event.type === 'assignment' && 'bg-warning/20 text-warning',
                          event.type === 'class' && 'bg-primary/20 text-primary',
                          event.type === 'study' && 'bg-success/20 text-success',
                          event.type === 'private' && 'bg-muted/20 text-muted',
                          event.type === 'other' && 'bg-secondary/20 text-secondary'
                        )}>
                          {event.type === 'exam' && <AlertTriangle className="h-5 w-5" />}
                          {event.type === 'assignment' && <BookOpen className="h-5 w-5" />}
                          {event.type === 'class' && <Calendar className="h-5 w-5" />}
                          {event.type === 'study' && <Target className="h-5 w-5" />}
                          {event.type === 'private' && <Lock className="h-5 w-5" />}
                          {event.type === 'other' && <MoreHorizontal className="h-5 w-5" />}
                        </div>
                        <div className="flex-1 min-w-0">
                          <p className="font-medium text-text truncate">{event.title}</p>
                          <p className="text-sm text-muted">
                            {formatDate(event.date)}
                            {event.start_time && ` • ${formatTime(event.start_time)}${event.end_time ? ` – ${formatTime(event.end_time)}` : ''}`}
                          </p>
                          {event.subject_name && (
                            <p className="text-xs text-muted mt-0.5">{event.subject_name}</p>
                          )}
                        </div>
                      </div>
                    ))
                )}
              </div>
            </CardBody>
          </Card>

          {/* Event Details Modal */}
          {selectedEvent && (
            <Modal isOpen={true} onClose={() => setSelectedEvent(null)} title={selectedEvent.title}>
              <div className="space-y-4">
                <div className="flex items-center gap-2">
                  <span className={clsx(
                    'badge',
                    selectedEvent.type === 'exam' && 'badge-danger',
                    selectedEvent.type === 'assignment' && 'badge-warning',
                    selectedEvent.type === 'class' && 'badge-primary',
                    selectedEvent.type === 'study' && 'badge-success',
                    selectedEvent.type === 'private' && 'badge-muted',
                    selectedEvent.type === 'other' && 'badge-secondary'
                  )}>
                    {selectedEvent.type}
                  </span>
                  {selectedEvent.subject_name && (
                    <span className="badge badge-secondary">{selectedEvent.subject_name}</span>
                  )}
                </div>
                <div className="space-y-2 text-sm">
                  <p><strong>Date:</strong> {formatDate(selectedEvent.date)}</p>
                  {selectedEvent.start_time && (
                    <p><strong>Time:</strong> {formatTime(selectedEvent.start_time)} – {formatTime(selectedEvent.end_time)}</p>
                  )}
                  {selectedEvent.all_day && <p className="text-success">All day event</p>}
                  {selectedEvent.description && <p><strong>Description:</strong> {selectedEvent.description}</p>}
                </div>
                <div className="flex justify-end gap-3 pt-4 border-t border-border">
                  <Button variant="outline" onClick={() => { openEditForm(selectedEvent); setSelectedEvent(null); }}>
                    Edit
                  </Button>
                  <Button variant="danger" onClick={() => { handleDeleteEvent(selectedEvent.id); setSelectedEvent(null); }}>
                    Delete
                  </Button>
                </div>
              </div>
            </Modal>
          )}

          {/* Event Form Modal */}
          {(showEventForm || editingEvent) && (
            <Modal
              isOpen={true}
              onClose={() => { setShowEventForm(false); setEditingEvent(null); }}
              title={editingEvent ? 'Edit Event' : 'Create Event'}
            >
              <CalendarEventForm
                event={editingEvent}
                onSubmit={editingEvent ? handleUpdateEvent : handleCreateEvent}
                onCancel={() => { setShowEventForm(false); setEditingEvent(null); }}
                subjects={subjects}
                loading={formLoading}
              />
            </Modal>
          )}
        </div>
      </div>
    </div>
  );
}

// Need imports
import { clsx } from 'clsx';
import { Calendar, BookOpen, Target, Lock, MoreHorizontal, AlertTriangle } from 'lucide-react';