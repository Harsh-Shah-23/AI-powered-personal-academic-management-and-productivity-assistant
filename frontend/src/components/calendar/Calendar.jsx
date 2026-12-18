import { useState, useMemo, useEffect } from 'react';
import { clsx } from 'clsx';
import { ChevronLeft, ChevronRight, Plus } from 'lucide-react';
import { Button } from '../ui/Button';
import { format, startOfMonth, endOfMonth, startOfWeek, endOfWeek, addMonths, subMonths, addDays, isSameMonth, isSameDay, isToday, parseISO } from 'date-fns';

const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

export function Calendar({ events = [], onDateClick, onEventClick, selectedDate, className, showEventForm = false, onCreateEvent }) {
  const [currentMonth, setCurrentMonth] = useState(new Date());

  const monthStart = useMemo(() => startOfMonth(currentMonth), [currentMonth]);
  const monthEnd = useMemo(() => endOfMonth(currentMonth), [currentMonth]);
  const calendarStart = useMemo(() => startOfWeek(monthStart, { weekStartsOn: 1 }), [monthStart]);
  const calendarEnd = useMemo(() => endOfWeek(monthEnd, { weekStartsOn: 1 }), [monthEnd]);

  const weeks = useMemo(() => {
    const weeks = [];
    let current = calendarStart;
    while (current <= calendarEnd) {
      const week = [];
      for (let i = 0; i < 7; i++) {
        week.push(new Date(current));
        current = addDays(current, 1);
      }
      weeks.push(week);
    }
    return weeks;
  }, [calendarStart, calendarEnd]);

  const eventsByDate = useMemo(() => {
    const map = {};
    events.forEach((event) => {
      const dateKey = format(parseISO(event.date), 'yyyy-MM-dd');
      if (!map[dateKey]) map[dateKey] = [];
      map[dateKey].push(event);
    });
    return map;
  }, [events]);

  const getEventsForDate = (date) => {
    const key = format(date, 'yyyy-MM-dd');
    return eventsByDate[key] || [];
  };

  const handleDateClick = (date) => {
    if (onDateClick) onDateClick(date);
  };

  const handleEventClick = (e, event) => {
    e.stopPropagation();
    if (onEventClick) onEventClick(event);
  };

  return (
    <div className={clsx('bg-surface border border-border rounded-xl overflow-hidden', className)}>
      {/* Header */}
      <div className="flex items-center justify-between p-4 border-b border-border">
        <div className="flex items-center gap-4">
          <Button variant="ghost" size="sm" onClick={() => setCurrentMonth(subMonths(currentMonth, 1))} aria-label="Previous month">
            <ChevronLeft className="h-5 w-5" />
          </Button>
          <h2 className="text-lg font-semibold text-text">{format(currentMonth, 'MMMM yyyy')}</h2>
          <Button variant="ghost" size="sm" onClick={() => setCurrentMonth(addMonths(currentMonth, 1))} aria-label="Next month">
            <ChevronRight className="h-5 w-5" />
          </Button>
        </div>
        <Button variant="primary" size="sm" onClick={() => setCurrentMonth(new Date())}>
          Today
        </Button>
      </div>

      {/* Day headers */}
      <div className="grid grid-cols-7 border-b border-border bg-muted/30">
        {DAYS.map((day) => (
          <div key={day} className="px-2 py-2 text-center text-xs font-medium text-muted">
            {day}
          </div>
        ))}
      </div>

      {/* Calendar grid */}
      <div className="grid grid-cols-7">
        {weeks.map((week, weekIndex) => (
          week.map((day, dayIndex) => {
            const dayEvents = getEventsForDate(day);
            const isCurrentMonth = isSameMonth(day, currentMonth);
            const isSelected = selectedDate && isSameDay(day, selectedDate);
            const isTodayDate = isToday(day);

            return (
              <button
                key={`${weekIndex}-${dayIndex}`}
                onClick={() => handleDateClick(day)}
                className={clsx(
                  'relative min-h-[100px] p-2 border-r border-b border-border',
                  'flex flex-col',
                  !isCurrentMonth && 'bg-muted/20 text-muted',
                  isCurrentMonth && 'bg-surface text-text',
                  isTodayDate && 'bg-primary-light/50',
                  isSelected && 'ring-2 ring-primary ring-inset',
                  'hover:bg-primary-light/30 transition-colors',
                  'text-left'
                )}
                style={{ borderRight: dayIndex === 6 ? 'none' : undefined }}
                aria-label={format(day, 'EEEE, MMMM d, yyyy')}
                aria-selected={isSelected}
                aria-current={isTodayDate ? 'date' : undefined}
              >
                <span className={clsx('font-medium', isTodayDate && 'text-primary')}>
                  {format(day, 'd')}
                </span>
                <div className="flex-1 overflow-hidden mt-1 space-y-1">
                  {dayEvents.slice(0, 3).map((event) => (
                    <div
                      key={event.id}
                      onClick={(e) => handleEventClick(e, event)}
                      className={clsx(
                        'truncate text-xs px-1.5 py-0.5 rounded',
                        'cursor-pointer hover:opacity-80',
                        event.type === 'exam' && 'bg-danger/20 text-danger',
                        event.type === 'assignment' && 'bg-warning/20 text-warning',
                        event.type === 'class' && 'bg-primary/20 text-primary',
                        event.type === 'study' && 'bg-success/20 text-success',
                        event.type === 'private' && 'bg-muted/50 text-muted',
                        event.type === 'other' && 'bg-secondary/20 text-secondary'
                      )}
                      title={event.title}
                    >
                      {event.title}
                    </div>
                  ))}
                  {dayEvents.length > 3 && (
                    <div className="text-xs text-muted/70 truncate">
                      +{dayEvents.length - 3} more
                    </div>
                  )}
                </div>
              </button>
            );
          })
        ))}
      </div>
    </div>
  );
}

export function CalendarEventForm({ event, onSubmit, onCancel, subjects = [], loading }) {
  const [formData, setFormData] = useState({
    title: '',
    date: format(new Date(), 'yyyy-MM-dd'),
    start_time: '',
    end_time: '',
    type: 'other',
    subject_id: '',
    description: '',
    all_day: false,
  });

  useEffect(() => {
    if (event) {
      setFormData({
        title: event.title,
        date: event.date,
        start_time: event.start_time || '',
        end_time: event.end_time || '',
        type: event.type,
        subject_id: event.subject_id || '',
        description: event.description || '',
        all_day: event.all_day,
      });
    }
  }, [event]);

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit(formData);
  };

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div>
        <label htmlFor="title" className="label">Title *</label>
        <input
          id="title"
          type="text"
          className="input"
          value={formData.title}
          onChange={(e) => setFormData({ ...formData, title: e.target.value })}
          required
        />
      </div>
      <div>
        <label htmlFor="date" className="label">Date *</label>
        <input
          id="date"
          type="date"
          className="input"
          value={formData.date}
          onChange={(e) => setFormData({ ...formData, date: e.target.value })}
          required
        />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="start_time" className="label">Start Time</label>
          <input
            id="start_time"
            type="time"
            className="input"
            value={formData.start_time}
            onChange={(e) => setFormData({ ...formData, start_time: e.target.value })}
          />
        </div>
        <div>
          <label htmlFor="end_time" className="label">End Time</label>
          <input
            id="end_time"
            type="time"
            className="input"
            value={formData.end_time}
            onChange={(e) => setFormData({ ...formData, end_time: e.target.value })}
          />
        </div>
      </div>
      <div>
        <label htmlFor="type" className="label">Type</label>
        <select
          id="type"
          className="select"
          value={formData.type}
          onChange={(e) => setFormData({ ...formData, type: e.target.value })}
        >
          <option value="class">Class</option>
          <option value="assignment">Assignment</option>
          <option value="exam">Exam</option>
          <option value="study">Study</option>
          <option value="private">Private</option>
          <option value="other">Other</option>
        </select>
      </div>
      {subjects.length > 0 && (
        <div>
          <label htmlFor="subject_id" className="label">Subject</label>
          <select
            id="subject_id"
            className="select"
            value={formData.subject_id}
            onChange={(e) => setFormData({ ...formData, subject_id: e.target.value })}
          >
            <option value="">None</option>
            {subjects.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
        </div>
      )}
      <div>
        <label htmlFor="description" className="label">Description</label>
        <textarea
          id="description"
          className="input min-h-[80px]"
          value={formData.description}
          onChange={(e) => setFormData({ ...formData, description: e.target.value })}
          rows={3}
        />
      </div>
      <div className="flex justify-end gap-3 pt-4">
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary" loading={loading}>
          {event ? 'Update' : 'Create'}
        </Button>
      </div>
    </form>
  );
}