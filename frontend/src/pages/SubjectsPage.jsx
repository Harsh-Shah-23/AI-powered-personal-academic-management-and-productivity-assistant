import { useState, useEffect } from 'react';
import { Plus, Edit, Trash2, BookOpen, Target, ChevronDown, ChevronUp } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { listSubjects, createSubject, updateSubject, deleteSubject, listSyllabus, createSyllabusItem, updateSyllabusItem, deleteSyllabusItem } from '../api';
import { clsx } from 'clsx';

export function SubjectsPage() {
  const [subjects, setSubjects] = useState([]);
  const [syllabus, setSyllabus] = useState({});
  const [loading, setLoading] = useState(true);
  const [showSubjectForm, setShowSubjectForm] = useState(false);
  const [editingSubject, setEditingSubject] = useState(null);
  const [expandedSubjects, setExpandedSubjects] = useState(new Set());
  const [formLoading, setFormLoading] = useState(false);
  const [syllabusForm, setSyllabusForm] = useState({ open: false, subject: null, item: null });

  useEffect(() => {
    loadSubjects();
  }, []);

  const loadSubjects = async () => {
    try {
      setLoading(true);
      const res = await listSubjects();
      const subjectsData = res.subjects || [];
      setSubjects(subjectsData);
      // Load syllabus for each subject
      await Promise.all(subjectsData.map(async (s) => {
        const syllabusRes = await listSyllabus(s.id);
        setSyllabus(prev => ({ ...prev, [s.id]: syllabusRes.items || [] }));
      }));
    } catch (err) {
      console.error('Failed to load subjects:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateSubject = async (data) => {
    try {
      setFormLoading(true);
      await createSubject(data);
      loadSubjects();
      setShowSubjectForm(false);
    } catch (err) {
      alert('Failed to create subject: ' + err.message);
    } finally {
      setFormLoading(false);
    }
  };

  const handleUpdateSubject = async (data) => {
    try {
      setFormLoading(true);
      await updateSubject(editingSubject.id, data);
      loadSubjects();
      setShowSubjectForm(false);
      setEditingSubject(null);
    } catch (err) {
      alert('Failed to update subject: ' + err.message);
    } finally {
      setFormLoading(false);
    }
  };

  const handleDeleteSubject = async (id) => {
    if (!confirm('Are you sure you want to delete this subject? This will also delete all related syllabus items.')) return;
    try {
      await deleteSubject(id);
      loadSubjects();
    } catch (err) {
      alert('Failed to delete subject: ' + err.message);
    }
  };

  const handleCreateSyllabusItem = async (subjectId, data) => {
    try {
      await createSyllabusItem(subjectId, data);
      loadSubjects();
    } catch (err) {
      alert('Failed to add syllabus item: ' + err.message);
    }
  };

  const handleUpdateSyllabusItem = async (id, data) => {
    try {
      await updateSyllabusItem(id, data);
      loadSubjects();
    } catch (err) {
      alert('Failed to update syllabus item: ' + err.message);
    }
  };

  const handleDeleteSyllabusItem = async (id) => {
    if (!confirm('Delete this syllabus item?')) return;
    try {
      await deleteSyllabusItem(id);
      loadSubjects();
    } catch (err) {
      alert('Failed to delete syllabus item: ' + err.message);
    }
  };

  const toggleSubject = (subjectId) => {
    setExpandedSubjects(prev => {
      const next = new Set(prev);
      if (next.has(subjectId)) next.delete(subjectId);
      else next.add(subjectId);
      return next;
    });
  };

  const getSubjectProgress = (subjectId) => {
    const items = syllabus[subjectId] || [];
    if (items.length === 0) return 0;
    const totalWeight = items.reduce((sum, item) => sum + (item.weight || 1), 0);
    const completedWeight = items
      .filter(item => item.status === 'done')
      .reduce((sum, item) => sum + (item.weight || 1), 0);
    return totalWeight > 0 ? Math.round((completedWeight / totalWeight) * 100) : 0;
  };

  const SubjectForm = ({ subject, onSubmit, onCancel, loading }) => (
    <form onSubmit={onSubmit} className="space-y-4">
      <div>
        <label htmlFor="name" className="label">Name *</label>
        <input
          id="name"
          type="text"
          className="input"
          defaultValue={subject?.name || ''}
          name="name"
          required
        />
      </div>
      <div>
        <label htmlFor="code" className="label">Code *</label>
        <input
          id="code"
          type="text"
          className="input"
          defaultValue={subject?.code || ''}
          name="code"
          required
        />
      </div>
      <div>
        <label htmlFor="credits" className="label">Credits</label>
        <input
          id="credits"
          type="number"
          className="input"
          defaultValue={subject?.credits || 3}
          name="credits"
          min="1"
          max="10"
        />
      </div>
      <div>
        <label htmlFor="color" className="label">Color</label>
        <input
          id="color"
          type="color"
          className="input h-10 w-20 cursor-pointer"
          defaultValue={subject?.color || '#6366f1'}
          name="color"
        />
      </div>
      <div className="flex justify-end gap-3 pt-4">
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary" loading={loading}>
          {subject ? 'Update' : 'Create'}
        </Button>
      </div>
    </form>
  );

  const SyllabusForm = ({ subject, item, onSubmit, onCancel }) => (
    <form onSubmit={(e) => { e.preventDefault(); const formData = new FormData(e.target); onSubmit(Object.fromEntries(formData)); }} className="space-y-4">
      <div>
        <label htmlFor="title" className="label">Topic *</label>
        <input
          id="title"
          type="text"
          className="input"
          defaultValue={item?.title || ''}
          name="title"
          required
        />
      </div>
      <div className="grid grid-cols-2 gap-4">
        <div>
          <label htmlFor="weight" className="label">Weight</label>
          <input
            id="weight"
            type="number"
            className="input"
            defaultValue={item?.weight || 1}
            name="weight"
            min="0.1"
            max="10"
            step="0.1"
          />
        </div>
        <div>
          <label htmlFor="status" className="label">Status</label>
          <select id="status" className="select" name="status" defaultValue={item?.status || 'not_started'}>
            <option value="not_started">Not Started</option>
            <option value="in_progress">In Progress</option>
            <option value="done">Done</option>
          </select>
        </div>
      </div>
      <div>
        <label htmlFor="description" className="label">Description</label>
        <textarea
          id="description"
          className="input min-h-[80px]"
          defaultValue={item?.description || ''}
          name="description"
          rows={3}
        />
      </div>
      <div className="flex justify-end gap-3 pt-4">
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
        <Button type="submit" variant="primary">
          {item ? 'Update' : 'Add'}
        </Button>
      </div>
    </form>
  );

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="page-header">
          <h1 className="page-title">Subjects</h1>
          <p className="page-subtitle">Manage your subjects and syllabus</p>
        </div>
        <div className="animate-pulse space-y-4">
          {[...Array(3)].map((_, i) => (
            <Card key={i}><CardBody><div className="h-20 bg-muted/50 rounded" /></CardBody></Card>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">Subjects</h1>
          <p className="page-subtitle">Manage your subjects and track syllabus progress</p>
        </div>
        <Button variant="primary" onClick={() => { setEditingSubject(null); setShowSubjectForm(true); }}>
          <Plus className="h-4 w-4" />
          Add Subject
        </Button>
      </div>

      {/* Subject List */}
      <div className="space-y-4">
        {subjects.length === 0 ? (
          <Card>
            <CardBody className="py-16">
              <div className="empty-state">
                <BookOpen className="h-12 w-12 text-muted/50" />
                <p className="empty-state-title">No subjects yet</p>
                <p className="empty-state-description">Add your first subject to start tracking</p>
                <Button variant="primary" onClick={() => { setEditingSubject(null); setShowSubjectForm(true); }} className="mt-4">
                  Add Subject
                </Button>
              </div>
            </CardBody>
          </Card>
        ) : (
          subjects.map((subject) => {
            const items = syllabus[subject.id] || [];
            const progress = getSubjectProgress(subject.id);
            const isExpanded = expandedSubjects.has(subject.id);

            return (
              <Card key={subject.id} className="overflow-hidden">
                <CardBody className="p-0">
                  {/* Subject Header */}
                  <div className="p-4 border-b border-border">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-4">
                        <button
                          onClick={() => toggleSubject(subject.id)}
                          className="p-1 rounded hover:bg-muted/50"
                          aria-expanded={isExpanded}
                        >
                          {isExpanded ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
                        </button>
                        <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ backgroundColor: subject.color }}>
                          <BookOpen className="h-5 w-5 text-white" />
                        </div>
                        <div>
                          <h3 className="font-semibold text-text">{subject.name}</h3>
                          <p className="text-sm text-muted">{subject.code} • {subject.credits} credits</p>
                        </div>
                      </div>
                      <div className="flex items-center gap-3">
                        <div className="w-32">
                          <div className="h-2 bg-muted rounded-full overflow-hidden">
                            <div
                              className="h-full bg-primary transition-all duration-300"
                              style={{ width: `${progress}%` }}
                            />
                          </div>
                        </div>
                        <span className="text-sm font-medium text-text">{progress}%</span>
                        <Button variant="ghost" size="sm" onClick={() => { setEditingSubject(subject); setShowSubjectForm(true); }}>
                          <Edit className="h-4 w-4" />
                        </Button>
                        <Button variant="ghost" size="sm" className="text-danger hover:bg-red-50" onClick={() => handleDeleteSubject(subject.id)}>
                          <Trash2 className="h-4 w-4" />
                        </Button>
                      </div>
                    </div>
                  </div>

                  {/* Syllabus Items (Expandable) */}
                  {isExpanded && (
                    <div className="p-4 border-t border-border bg-muted/20">
                      <div className="flex items-center justify-between mb-4">
                        <h4 className="font-medium text-text">Syllabus ({items.length} topics)</h4>
                        <Button size="sm" variant="outline" onClick={() => setSyllabusForm({ open: true, subject, item: null })}>
                          <Plus className="h-3.5 w-3.5" />
                          Add Topic
                        </Button>
                      </div>
                      {items.length === 0 ? (
                        <div className="empty-state py-8">
                          <Target className="h-10 w-10 text-muted/50" />
                          <p className="empty-state-title">No syllabus topics yet</p>
                          <p className="empty-state-description">Add topics to track your progress</p>
                        </div>
                      ) : (
                        <div className="space-y-2">
                          {items.map((item) => (
                            <div key={item.id} className="flex items-center gap-3 p-3 bg-surface rounded-lg border border-border">
                              <div className="flex items-center gap-2">
                                <input
                                  type="checkbox"
                                  checked={item.status === 'done'}
                                  onChange={(e) => handleUpdateSyllabusItem(item.id, { status: e.target.checked ? 'done' : 'not_started' })}
                                  className="rounded border-border text-primary focus:ring-primary"
                                />
                                <span className={clsx('font-medium', item.status === 'done' && 'line-through text-muted')}>
                                  {item.title}
                                </span>
                              </div>
                              <span className="badge badge-secondary ml-auto">{item.weight || 1}x</span>
                              <span className={clsx('badge', item.status === 'done' && 'badge-success', item.status === 'in_progress' && 'badge-warning', item.status === 'not_started' && 'badge-muted')}>
                                {item.status.replace('_', ' ')}
                              </span>
                              <Button variant="ghost" size="sm" onClick={() => setSyllabusForm({ open: true, subject, item })}>
                                <Edit className="h-3.5 w-3.5" />
                              </Button>
                              <Button variant="ghost" size="sm" className="text-danger hover:bg-red-50" onClick={() => handleDeleteSyllabusItem(item.id)}>
                                <Trash2 className="h-3.5 w-3.5" />
                              </Button>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </CardBody>
              </Card>
            );
          })
        )}
      </div>

      {/* Subject Form Modal */}
      {(showSubjectForm || editingSubject) && (
        <Modal
          isOpen={true}
          onClose={() => { setShowSubjectForm(false); setEditingSubject(null); }}
          title={editingSubject ? 'Edit Subject' : 'Add Subject'}
        >
          <SubjectForm
            subject={editingSubject}
            onSubmit={editingSubject ? handleUpdateSubject : handleCreateSubject}
            onCancel={() => { setShowSubjectForm(false); setEditingSubject(null); }}
            loading={formLoading}
          />
        </Modal>
      )}

      {/* Syllabus Form Modal */}
      {syllabusForm.open && (
        <Modal
          isOpen={true}
          onClose={() => setSyllabusForm({ open: false, subject: null, item: null })}
          title={syllabusForm.item ? 'Edit Topic' : 'Add Topic'}
        >
          <SyllabusForm
            subject={syllabusForm.subject}
            item={syllabusForm.item}
            onSubmit={(data) => {
              if (syllabusForm.item) {
                handleUpdateSyllabusItem(syllabusForm.item.id, data);
              } else {
                handleCreateSyllabusItem(syllabusForm.subject.id, data);
              }
              setSyllabusForm({ open: false, subject: null, item: null });
            }}
            onCancel={() => setSyllabusForm({ open: false, subject: null, item: null })}
          />
        </Modal>
      )}
    </div>
  );
}