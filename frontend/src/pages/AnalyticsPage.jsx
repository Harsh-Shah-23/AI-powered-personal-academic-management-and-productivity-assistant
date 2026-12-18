import { useState, useEffect } from 'react';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, Legend } from 'recharts';
import { BookOpen, TrendingUp, AlertTriangle, Target, Download } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { StatCard } from '../components/ui/Table';
import { analyticsSummary, subjectPerformance, marksTrend, studyWorkload, upcoming, marksRequired } from '../api';
import { clsx } from 'clsx';

const COLORS = ['#6366f1', '#0ea5e9', '#22c55e', '#f59e0b', '#ef4444', '#ec4899', '#8b5cf6', '#14b8a6'];

export function AnalyticsPage() {
  const [summary, setSummary] = useState(null);
  const [subjectPerformances, setSubjectPerformances] = useState({});
  const [marksTrendData, setMarksTrendData] = useState([]);
  const [workloadData, setWorkloadData] = useState([]);
  const [upcomingData, setUpcomingData] = useState({ exams: [], assignments: [] });
  const [loading, setLoading] = useState(true);
  const [selectedSubject, setSelectedSubject] = useState(null);
  const [marksRequiredData, setMarksRequiredData] = useState(null);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    try {
      setLoading(true);
      const [summaryRes, trendRes, workloadRes, upcomingRes] = await Promise.all([
        analyticsSummary(),
        marksTrend({ days: 30 }),
        studyWorkload({ days: 14 }),
        upcoming({ days: 30 }),
      ]);
      setSummary(summaryRes.summary);
      setMarksTrendData(trendRes.trend || []);
      setWorkloadData(workloadRes.workload || []);
      setUpcomingData({
        exams: upcomingRes.exams || [],
        assignments: upcomingRes.assignments || [],
      });

      // Load performance for each subject
      if (summaryRes.summary?.subjects) {
        await Promise.all(summaryRes.summary.subjects.map(async (s) => {
          const perf = await subjectPerformance(s.id);
          setSubjectPerformances(prev => ({ ...prev, [s.id]: perf.performance }));
        }));
      }
    } catch (err) {
      console.error('Failed to load analytics:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleMarksRequired = async (subjectId, target = 75) => {
    try {
      const res = await marksRequired(subjectId, target);
      setMarksRequiredData(res);
      setSelectedSubject(subjectId);
    } catch (err) {
      alert('Failed to calculate marks required: ' + err.message);
    }
  };

  // Prepare chart data
  const subjectComparisonData = summary?.subjects?.map((s, i) => ({
    name: s.code,
    average: s.avg_percentage || 0,
    target: 75,
    color: COLORS[i % COLORS.length],
  })) || [];

  const marksTrendChartData = marksTrendData.map(item => ({
    date: new Date(item.date).toLocaleDateString(undefined, { month: 'short', day: 'numeric' }),
    average: item.average,
    subject: item.subject_code,
  }));

  const workloadChartData = workloadData.map(item => ({
    date: new Date(item.date).toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' }),
    planned_hours: item.planned_hours || 0,
    actual_hours: item.actual_hours || 0,
  }));

  const syllabusProgressData = summary?.subjects?.map((s, i) => ({
    name: s.code,
    progress: s.syllabus_progress_pct || 0,
    color: COLORS[i % COLORS.length],
  })) || [];

  const upcomingExamsData = upcomingData.exams.slice(0, 5).map((e, i) => ({
    name: e.title.length > 15 ? e.title.substring(0, 15) + '...' : e.title,
    days_left: Math.ceil((new Date(e.exam_date) - new Date()) / (1000 * 60 * 60 * 24)),
    subject: e.subject_code,
    color: COLORS[i % COLORS.length],
  }));

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="page-header">
          <h1 className="page-title">Analytics</h1>
          <p className="page-subtitle">Track your academic performance and progress</p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
          {[...Array(4)].map((_, i) => (
            <StatCard key={i} label="Loading..." value="—" className="animate-pulse" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {[...Array(4)].map((_, i) => (
            <Card key={i} className="animate-pulse"><CardBody><div className="h-64 bg-muted/50 rounded" /></CardBody></Card>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Analytics</h1>
          <p className="page-subtitle">Track your academic performance and progress</p>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          label="Overall Average"
          value={`${summary?.overall_avg?.toFixed(1) || '—'}%`}
          trend={summary?.overall_avg ? Math.round(summary.overall_avg - 75) : undefined}
          trendLabel="vs 75% target"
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
          icon={<AlertTriangle className="h-8 w-8" />}
        />
        <StatCard
          label="Upcoming Exams"
          value={upcomingData.exams.length}
          icon={<Target className="h-8 w-8" />}
        />
      </div>

      {/* Charts Row 1 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Subject Performance Comparison */}
        <Card>
          <CardBody>
            <h3 className="font-semibold text-text mb-4">Subject Performance Comparison</h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={subjectComparisonData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 12 }} />
                  <YAxis type="category" dataKey="name" tick={{ fill: '#1e293b', fontSize: 12, fontWeight: 500 }} width={60} />
                  <Tooltip
                    formatter={(value) => [`${value.toFixed(1)}%`, 'Average']}
                    contentStyle={{ backgroundColor: '#fff', border: '1px solid #e2e8f0', borderRadius: '8px' }}
                  />
                  <Legend />
                  <Bar dataKey="average" name="Your Average" radius={[0, 4, 4, 0]}>
                    {subjectComparisonData.map((entry, index) => (
                      <Cell key={`average-${index}`} fill={entry.color} />
                    ))}
                  </Bar>
                  <Bar dataKey="target" name="Target (75%)" radius={[0, 4, 4, 0]} fill="#e2e8f0" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardBody>
        </Card>

        {/* Syllabus Progress */}
        <Card>
          <CardBody>
            <h3 className="font-semibold text-text mb-4">Syllabus Completion by Subject</h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={syllabusProgressData} layout="vertical">
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis type="number" domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 12 }} />
                  <YAxis type="category" dataKey="name" tick={{ fill: '#1e293b', fontSize: 12, fontWeight: 500 }} width={60} />
                  <Tooltip
                    formatter={(value) => [`${value.toFixed(1)}%`, 'Progress']}
                    contentStyle={{ backgroundColor: '#fff', border: '1px solid #e2e8f0', borderRadius: '8px' }}
                  />
                  <Bar dataKey="progress" name="Progress" radius={[0, 4, 4, 0]}>
                    {syllabusProgressData.map((entry, index) => (
                      <Cell key={`progress-${index}`} fill={entry.color} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Charts Row 2 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Marks Trend */}
        <Card>
          <CardBody>
            <h3 className="font-semibold text-text mb-4">Marks Trend (Last 30 Days)</h3>
            <div className="h-72">
              {marksTrendChartData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={marksTrendChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 11 }} />
                    <YAxis domain={[0, 100]} tick={{ fill: '#64748b', fontSize: 12 }} />
                    <Tooltip
                      formatter={(value) => [`${value.toFixed(1)}%`, 'Average']}
                      contentStyle={{ backgroundColor: '#fff', border: '1px solid #e2e8f0', borderRadius: '8px' }}
                    />
                    <Legend />
                    <Line
                      type="monotone"
                      dataKey="average"
                      stroke="#6366f1"
                      strokeWidth={2}
                      dot={{ fill: '#6366f1', strokeWidth: 2 }}
                      activeDot={{ r: 6 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              ) : (
                <div className="empty-state h-72">
                  <TrendingUp className="h-12 w-12 text-muted/50" />
                  <p className="empty-state-title">No marks data yet</p>
                  <p className="empty-state-description">Add marks to see trends</p>
                </div>
              )}
            </div>
          </CardBody>
        </Card>

        {/* Study Workload */}
        <Card>
          <CardBody>
            <h3 className="font-semibold text-text mb-4">Study Workload (Last 14 Days)</h3>
            <div className="h-72">
              {workloadChartData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={workloadChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="date" tick={{ fill: '#64748b', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#64748b', fontSize: 12 }} />
                    <Tooltip
                      formatter={(value, name) => [`${value}h`, name === 'planned_hours' ? 'Planned' : 'Actual']}
                      contentStyle={{ backgroundColor: '#fff', border: '1px solid #e2e8f0', borderRadius: '8px' }}
                    />
                    <Legend />
                    <Bar dataKey="planned_hours" name="Planned" fill="#6366f1" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="actual_hours" name="Actual" fill="#22c55e" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : (
                <div className="empty-state h-72">
                  <BookOpen className="h-12 w-12 text-muted/50" />
                  <p className="empty-state-title">No study data yet</p>
                  <p className="empty-state-description">Generate a study plan to track workload</p>
                </div>
              )}
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Upcoming Exams & Marks Required */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Upcoming Exams Timeline */}
        <Card>
          <CardBody>
            <h3 className="font-semibold text-text mb-4">Upcoming Exams Countdown</h3>
            {upcomingExamsData.length > 0 ? (
              <div className="space-y-3">
                {upcomingExamsData.map((exam, i) => (
                  <div key={exam.name} className="flex items-center gap-4 p-3 bg-muted/30 rounded-lg">
                    <div className="w-12 h-12 rounded-full flex items-center justify-center text-white font-bold text-lg"
                      style={{ backgroundColor: exam.color }}>
                      {exam.days_left > 0 ? exam.days_left : 'Today'}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="font-medium text-text truncate">{exam.name}</p>
                      <p className="text-sm text-muted">{exam.subject} • {exam.days_left > 0 ? `${exam.days_left} days left` : 'Exam today!'}</p>
                    </div>
                    <span className={clsx('badge', exam.days_left <= 2 ? 'badge-danger' : exam.days_left <= 7 ? 'badge-warning' : 'badge-success')}>
                      {exam.days_left > 0 ? `${exam.days_left}d` : 'Now'}
                    </span>
                  </div>
                ))}
              </div>
            ) : (
              <div className="empty-state py-8">
                <Target className="h-10 w-10 text-muted/50" />
                <p className="empty-state-title">No upcoming exams</p>
              </div>
            )}
          </CardBody>
        </Card>

        {/* Marks Required Calculator */}
        <Card>
          <CardBody>
            <h3 className="font-semibold text-text mb-4">Marks Required Calculator</h3>
            <p className="text-sm text-muted mb-4">Select a subject to see what marks you need on remaining assessments to hit your target.</p>
            <div className="space-y-4">
              <select
                className="select"
                value={selectedSubject || ''}
                onChange={(e) => handleMarksRequired(e.target.value)}
              >
                <option value="">Select a subject...</option>
                {summary?.subjects?.map((s) => (
                  <option key={s.id} value={s.id}>{s.name} ({s.code})</option>
                ))}
              </select>

              {marksRequiredData && (
                <div className="space-y-3 p-4 bg-muted/30 rounded-lg">
                  <div className="flex items-center justify-between">
                    <span className="font-medium">Target Average</span>
                    <span className="text-2xl font-bold text-primary">{marksRequiredData.target}%</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="font-medium">Current Average</span>
                    <span className="text-xl font-semibold">{marksRequiredData.current_avg.toFixed(1)}%</span>
                  </div>
                  <div className="flex items-center justify-between border-t border-border pt-3">
                    <span className="font-medium text-danger">Required on Remaining</span>
                    <span className="text-xl font-bold text-danger">{marksRequiredData.required_score.toFixed(1)}%</span>
                  </div>
                  <p className="text-xs text-muted">
                    {marksRequiredData.assumptions || 'Assumes equal weight for remaining assessments.'}
                  </p>
                  {marksRequiredData.required_score > 100 && (
                    <p className="text-sm text-danger">⚠ Target may not be achievable with remaining assessments.</p>
                  )}
                </div>
              )}

              {!selectedSubject && (
                <div className="empty-state py-8">
                  <Target className="h-10 w-10 text-muted/50" />
                  <p className="empty-state-title">Select a subject</p>
                  <p className="empty-state-description">Choose a subject above to calculate required marks</p>
                </div>
              )}
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Weak Subjects Detail */}
      {summary?.weak_subjects?.length > 0 && (
        <Card>
          <CardBody>
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-semibold text-text">Subjects Needing Attention</h3>
              <AlertTriangle className="h-5 w-5 text-danger" />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {summary.weak_subjects.map((subjectId) => {
                const subject = summary.subjects.find(s => s.id === subjectId);
                const perf = subjectPerformances[subjectId];
                if (!subject) return null;
                return (
                  <div key={subjectId} className="p-4 border border-danger/20 bg-red-50 rounded-lg">
                    <div className="flex items-start justify-between">
                      <div>
                        <h4 className="font-medium text-text">{subject.name}</h4>
                        <p className="text-sm text-muted">{subject.code} • {subject.credits} credits</p>
                      </div>
                      <span className="badge badge-danger">{subject.avg_percentage.toFixed(1)}%</span>
                    </div>
                    {perf && (
                      <div className="mt-3 space-y-2">
                        <div className="flex justify-between text-sm">
                          <span className="text-muted">Assessments</span>
                          <span>{perf.assessment_count}</span>
                        </div>
                        <div className="flex justify-between text-sm">
                          <span className="text-muted">Weighted Avg</span>
                          <span>{perf.weighted_avg.toFixed(1)}%</span>
                        </div>
                        <div className="flex justify-between text-sm">
                          <span className="text-muted">Trend</span>
                          <span className={perf.trend > 0 ? 'text-success' : perf.trend < 0 ? 'text-danger' : 'text-muted'}>
                            {perf.trend > 0 ? '↑' : perf.trend < 0 ? '↓' : '→'} {Math.abs(perf.trend).toFixed(1)}%
                          </span>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </CardBody>
        </Card>
      )}
    </div>
  );
}