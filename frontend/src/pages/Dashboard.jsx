import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { format, parseISO, isToday, isTomorrow, isPast, addDays } from 'date-fns';
import {
  Calendar,
  BookOpen,
  AlertTriangle,
  TrendingUp,
  Target,
  Clock,
  CheckCircle,
  ExternalLink,
} from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { StatCard } from '../components/ui/Table';
import { Calendar as CalendarComponent } from '../components/calendar/Calendar';
import { analyticsSummary, upcoming, listAssignments, listExams, listSubjects, listStudySessions } from '../api';
import { formatDate, formatTime } from '../api';

export function Dashboard() {
  const [summary, setSummary] = useState(null);
  const [upcomingItems, setUpcomingItems] = useState({ assignments: [], exams: [], classes: [] });
  const [todaySessions, setTodaySessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [summaryRes, upcomingRes, assignmentsRes, examsRes, sessionsRes] = await Promise.all([
        analyticsSummary(),
        upcoming({ days: 7 }),
        listAssignments({ status: 'not_started,in_progress', limit: 5 }),
        listExams({ upcoming_days: 7, limit: 5 }),
        listStudySessions({ date: format(new Date(), 'yyyy-MM-dd') }),
      ]);
      setSummary(summaryRes.summary);
      setUpcomingItems({
        assignments: upcomingRes.assignments || [],
        exams: upcomingRes.exams || [],
        classes: upcomingRes.classes || [],
      });
      setTodaySessions(sessionsRes.sessions || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <StatCard key={i} label="Loading..." value="—" className="animate-pulse" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {[...Array(3)].map((_, i) => (
            <Card key={i} className="animate-pulse"><CardBody><div className="h-64 bg-muted/50 rounded" /></CardBody></Card>
          ))}
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="empty-state">
        <AlertTriangle className="h-12 w-12 text-danger" />
        <h2 className="empty-state-title">Failed to load dashboard</h2>
        <p className="empty-state-description">{error}</p>
        <Button variant="primary" onClick={loadData} className="mt-4">Retry</Button>
      </div>
    );
  }

  const today = new Date();
  const todayStr = format(today, 'yyyy-MM-dd');
  const todayClasses = upcomingItems.classes.filter(c => c.date === todayStr);
  const tomorrowClasses = upcomingItems.classes.filter(c => c.date === format(addDays(today, 1), 'yyyy-MM-dd'));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-subtitle">{format(today, 'EEEE, MMMM d, yyyy')}</p>
        </div>
        <Button variant="primary" asChild>
          <Link to="/planner">Generate Study Plan</Link>
        </Button>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Overall Average"
          value={`${summary?.overall_avg?.toFixed(1) || '—'}%`}
          trend={summary?.overall_avg ? Math.round(summary.overall_avg - 75) : undefined}
          trendLabel="vs baseline"
          icon={<TrendingUp className="h-8 w-8" />}
        />
        <StatCard
          label="Syllabus Progress"
          value={`${summary?.syllabus_progress_pct?.toFixed(1) || '—'}%`}
          icon={<BookOpen className="h-8 w-8" />}
        />
        <StatCard
          label="Weak Subjects"
          value={summary?.weak_subjects?.length || 0}
          variant={summary?.weak_subjects?.length ? 'danger' : 'success'}
          icon={<Target className="h-8 w-8" />}
        />
        <StatCard
          label="Upcoming Exams"
          value={upcomingItems.exams.length}
          icon={<Calendar className="h-8 w-8" />}
        />
      </div>

      {/* Main Content Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column - Today's Schedule & Upcoming */}
        <div className="lg:col-span-2 space-y-6">
          {/* Today's Classes */}
          <Card>
            <CardBody className="p-0">
              <div className="card-header">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-text">Today's Classes</h3>
                  <Button variant="ghost" size="sm" asChild>
                    <Link to="/calendar">View all <ExternalLink className="h-3.5 w-3.5" /></Link>
                  </Button>
                </div>
              </div>
              {todayClasses.length === 0 ? (
                <div className="empty-state p-8">
                  <Calendar className="h-12 w-12 text-muted/50" />
                  <p className="empty-state-title">No classes today</p>
                  <p className="empty-state-description">Enjoy your free day!</p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {todayClasses.map((cls) => (
                    <div key={cls.id} className="flex items-center gap-4 p-4 hover:bg-muted/30">
                      <div className="flex items-center justify-center w-12 h-12 rounded-lg bg-primary/10 text-primary">
                        <Clock className="h-6 w-6" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-text truncate">{cls.title || cls.subject_name}</p>
                        <p className="text-sm text-muted">
                          {formatTime(cls.start_time)} – {formatTime(cls.end_time)}
                          {cls.location && ` • ${cls.location}`}
                        </p>
                      </div>
                      <span className="badge badge-primary">{cls.activity || 'class'}</span>
                    </div>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>

          {/* Today's Study Sessions */}
          <Card>
            <CardBody className="p-0">
              <div className="card-header">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-text">Today's Study Plan</h3>
                  <Button variant="ghost" size="sm" asChild>
                    <Link to="/planner">View planner <ExternalLink className="h-3.5 w-3.5" /></Link>
                  </Button>
                </div>
              </div>
              {todaySessions.length === 0 ? (
                <div className="empty-state p-8">
                  <Target className="h-12 w-12 text-muted/50" />
                  <p className="empty-state-title">No study sessions scheduled</p>
                  <p className="empty-state-description">Generate a study plan to get started</p>
                  <Button variant="primary" asChild className="mt-4">
                    <Link to="/planner">Generate Plan</Link>
                  </Button>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {todaySessions.map((session) => (
                    <div key={session.id} className="flex items-center gap-4 p-4 hover:bg-muted/30">
                      <div className={clsx(
                        'flex items-center justify-center w-12 h-12 rounded-lg',
                        session.status === 'done' && 'bg-success/10 text-success',
                        session.status === 'scheduled' && 'bg-primary/10 text-primary',
                        session.status === 'cancelled' && 'bg-muted/50 text-muted'
                      )}>
                        {session.status === 'done' ? (
                          <CheckCircle className="h-6 w-6" />
                        ) : (
                          <BookOpen className="h-6 w-6" />
                        )}
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className={clsx('font-medium truncate', session.status === 'done' && 'line-through text-muted')}>
                          {session.subject_name}
                        </p>
                        <p className="text-sm text-muted">
                          {formatTime(session.start_time)} – {formatTime(session.end_time)}
                          {session.source === 'ai' && ' • AI suggested'}
                        </p>
                      </div>
                      <span className={clsx(
                        'badge',
                        session.status === 'done' && 'badge-success',
                        session.status === 'scheduled' && 'badge-primary',
                        session.status === 'cancelled' && 'badge-muted'
                      )}>
                        {session.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>

          {/* Upcoming Assignments */}
          <Card>
            <CardBody className="p-0">
              <div className="card-header">
                <h3 className="font-semibold text-text">Upcoming Assignments</h3>
              </div>
              {upcomingItems.assignments.length === 0 ? (
                <div className="empty-state p-8">
                  <CheckCircle className="h-12 w-12 text-muted/50" />
                  <p className="empty-state-title">No pending assignments</p>
                  <p className="empty-state-description">All caught up!</p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {upcomingItems.assignments.slice(0, 5).map((a) => (
                    <div key={a.id} className="flex items-center justify-between p-4 hover:bg-muted/30">
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-text truncate">{a.title}</p>
                        <p className="text-sm text-muted">
                          {a.subject_name} • Due {formatDate(a.due_date)}
                          {a.estimated_hours && ` • ~${a.estimated_hours}h`}
                        </p>
                      </div>
                      <div className="flex items-center gap-3">
                        <span className={clsx('badge', a.priority === 'high' && 'badge-danger', a.priority === 'medium' && 'badge-warning', a.priority === 'low' && 'badge-success')}>
                          {a.priority}
                        </span>
                        <Button variant="ghost" size="sm" asChild>
                          <Link to={`/subjects/${a.subject_id}?tab=assignments`}>View</Link>
                        </Button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>
        </div>

        {/* Right Column - Exams & Quick Actions */}
        <div className="space-y-6">
          {/* Upcoming Exams */}
          <Card>
            <CardBody className="p-0">
              <div className="card-header">
                <div className="flex items-center justify-between">
                  <h3 className="font-semibold text-text">Upcoming Exams</h3>
                  <Button variant="ghost" size="sm" asChild>
                    <Link to="/calendar">View all <ExternalLink className="h-3.5 w-3.5" /></Link>
                  </Button>
                </div>
              </div>
              {upcomingItems.exams.length === 0 ? (
                <div className="empty-state p-8">
                  <AlertTriangle className="h-12 w-12 text-muted/50" />
                  <p className="empty-state-title">No upcoming exams</p>
                  <p className="empty-state-description">Focus on assignments for now</p>
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {upcomingItems.exams.slice(0, 5).map((exam) => (
                    <div key={exam.id} className="flex items-start gap-4 p-4 hover:bg-muted/30">
                      <div className="flex items-center justify-center w-12 h-12 rounded-lg bg-danger/10 text-danger flex-shrink-0">
                        <AlertTriangle className="h-6 w-6" />
                      </div>
                      <div className="flex-1 min-w-0">
                        <p className="font-medium text-text truncate">{exam.title}</p>
                        <p className="text-sm text-muted">
                          {exam.subject_name} • {formatDate(exam.exam_date)}
                          {exam.start_time && ` at ${formatTime(exam.start_time)}`}
                          {exam.venue && ` • ${exam.venue}`}
                        </p>
                        <p className="text-xs text-muted mt-1">
                          Type: {exam.exam_type} • Max marks: {exam.max_marks}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>

          {/* Quick Actions */}
          <Card>
            <CardBody>
              <h3 className="font-semibold text-text mb-4">Quick Actions</h3>
              <div className="space-y-3">
                <Button variant="outline" className="w-full justify-start gap-3" asChild>
                  <Link to="/import">
                    <Upload className="h-5 w-5" />
                    Import Data
                  </Link>
                </Button>
                <Button variant="outline" className="w-full justify-start gap-3" asChild>
                  <Link to="/subjects">
                    <BookOpen className="h-5 w-5" />
                    Manage Subjects
                  </Link>
                </Button>
                <Button variant="outline" className="w-full justify-start gap-3" asChild>
                  <Link to="/assistant">
                    <Bot className="h-5 w-5" />
                    Ask Assistant
                  </Link>
                </Button>
                <Button variant="outline" className="w-full justify-start gap-3" asChild>
                  <Link to="/analytics">
                    <TrendingUp className="h-5 w-5" />
                    View Analytics
                  </Link>
                </Button>
                <Button variant="outline" className="w-full justify-start gap-3" asChild>
                  <Link to="/settings">
                    <ExternalLink className="h-5 w-5" />
                    Settings
                  </Link>
                </Button>
              </div>
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}

// Need to import clsx and Upload
import { clsx } from 'clsx';
import { Upload } from 'lucide-react';