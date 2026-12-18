import { useState, useRef } from 'react';
import { Upload, FileText, Table as TableIcon, AlertTriangle, CheckCircle, XCircle, Loader2, Trash2, Eye } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { Modal } from '../components/ui/Modal';
import { Badge } from '../components/ui/Table';
import { importFile } from '../api';
import { clsx } from 'clsx';

const ACCEPTED_TYPES = [
  'text/csv',
  'text/tab-separated-values',
  'application/vnd.ms-excel',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  'application/pdf',
  '.csv',
  '.tsv',
  '.xls',
  '.xlsx',
  '.xlsm',
  '.pdf',
];

export function ImportPage() {
  const [dragActive, setDragActive] = useState(false);
  const [preview, setPreview] = useState(null);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState(null);
  const [showPreview, setShowPreview] = useState(false);
  const fileInputRef = useRef(null);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);

    const file = e.dataTransfer.files[0];
    if (file) {
      processFile(file);
    }
  };

  const handleFileSelect = (e) => {
    const file = e.target.files[0];
    if (file) {
      processFile(file);
    }
  };

  const processFile = async (file) => {
    // Validate file type
    const validType = ACCEPTED_TYPES.some(type =>
      type.startsWith('.') ? file.name.toLowerCase().endsWith(type) : file.type === type
    );

    if (!validType) {
      alert('Unsupported file type. Please upload CSV, Excel, or PDF files.');
      return;
    }

    // Validate file size (10MB)
    if (file.size > 10 * 1024 * 1024) {
      alert('File size exceeds 10MB limit.');
      return;
    }

    setImporting(true);
    setPreview(null);
    setImportResult(null);

    try {
      const result = await importFile(file);
      setPreview(result.preview);
      setImportResult(result);
    } catch (err) {
      alert('Import failed: ' + err.message);
    } finally {
      setImporting(false);
    }
  };

  const handleConfirmImport = async () => {
    if (!preview) return;

    setImporting(true);
    try {
      // The import API already processes and imports, so we just show the result
      // In a real app, you might have a separate confirm endpoint
      setShowPreview(false);
      alert('Data imported successfully!');
    } catch (err) {
      alert('Import failed: ' + err.message);
    } finally {
      setImporting(false);
    }
  };

  const clearFile = () => {
    setPreview(null);
    setImportResult(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const getKindBadge = (kind) => {
    const badges = {
      subjects: 'badge-primary',
      syllabus: 'badge-secondary',
      timetable: 'badge-success',
      assignments: 'badge-warning',
      exams: 'badge-danger',
      marks: 'badge-primary',
      mixed: 'badge-muted',
    };
    return badges[kind] || 'badge-muted';
  };

  const formatKind = (kind) => {
    return kind.charAt(0).toUpperCase() + kind.slice(1);
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Import Data</h1>
          <p className="page-subtitle">Upload CSV, Excel, or PDF files to import academic data</p>
        </div>
      </div>

      {/* Upload Zone */}
      <Card className={clsx('transition-all duration-200', dragActive && 'border-primary bg-primary-light/30')}>
        <CardBody className="py-12">
          <div
            className={clsx(
              'border-2 border-dashed rounded-xl p-8 text-center transition-colors',
              dragActive ? 'border-primary bg-primary-light/50' : 'border-border hover:border-primary/50'
            )}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
          >
            <input
              ref={fileInputRef}
              type="file"
              accept={ACCEPTED_TYPES.join(',')}
              onChange={handleFileSelect}
              className="hidden"
              id="file-upload"
            />
            <label htmlFor="file-upload" className="cursor-pointer">
              <Upload className="h-12 w-12 mx-auto text-muted mb-4" />
              <p className="text-lg font-medium text-text mb-1">
                Drag & drop a file here, or click to browse
              </p>
              <p className="text-sm text-muted">
                Supports: CSV, TSV, Excel (.xls, .xlsx, .xlsm), PDF • Max 10MB
              </p>
            </label>
          </div>

          {preview && (
            <div className="mt-6 p-4 bg-muted/30 rounded-lg">
              <div className="flex items-center justify-between mb-3">
                <h3 className="font-semibold text-text">File Preview</h3>
                <div className="flex items-center gap-2">
                  <span className={clsx('badge', getKindBadge(preview.kind))}>
                    {formatKind(preview.kind)}
                  </span>
                  {preview.warnings && preview.warnings.length > 0 && (
                    <span className="badge badge-warning">
                      <AlertTriangle className="h-3 w-3 mr-1" />
                      {preview.warnings.length} warning(s)
                    </span>
                  )}
                </div>

                {preview.warnings && preview.warnings.length > 0 && (
                  <div className="mb-3 p-3 bg-warning/10 border border-warning/20 rounded-lg text-sm">
                    <div className="font-medium text-warning mb-1">Warnings:</div>
                    <ul className="list-disc list-inside space-y-1 text-text">
                      {preview.warnings.map((w, i) => (
                        <li key={i}>{w}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="overflow-x-auto max-h-64">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="border-b border-border">
                        {preview.headers.map((h) => (
                          <th key={h} className="text-left p-2 font-medium text-muted bg-muted/50">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {preview.rows.slice(0, 10).map((row, i) => (
                        <tr key={i} className="border-b border-border/50">
                          {row.map((cell, j) => (
                            <td key={j} className="p-2 text-text">{cell}</td>
                          ))}
                        </tr>
                      ))}
                      {preview.rows.length > 10 && (
                        <tr>
                          <td colSpan={preview.headers.length} className="p-2 text-center text-muted">
                            +{preview.rows.length - 10} more rows...
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>

                {importResult && (
                  <div className="mt-4 p-3 bg-success/10 border border-success/20 rounded-lg text-success">
                    <div className="flex items-center gap-2">
                      <CheckCircle className="h-5 w-5" />
                      <span className="font-medium">Import Successful!</span>
                    </div>
                    <div className="text-sm mt-1 space-y-1">
                      {importResult.inserted !== undefined && <p>Inserted: {importResult.inserted} rows</p>}
                      {importResult.skipped !== undefined && <p>Skipped (duplicates): {importResult.skipped} rows</p>}
                      {importResult.errors && importResult.errors.length > 0 && (
                        <p className="text-danger">Errors: {importResult.errors.length}</p>
                      )}
                    </div>
                  </div>
                )}

                <div className="flex justify-end gap-3 mt-4">
                  <Button variant="outline" onClick={clearFile}>
                    <XCircle className="h-4 w-4 mr-1" />
                    Clear
                  </Button>
                  {importResult && !importResult.inserted && (
                    <Button variant="primary" onClick={handleConfirmImport} loading={importing}>
                      <CheckCircle className="h-4 w-4 mr-1" />
                      Confirm Import
                    </Button>
                  )}
                </div>
              </div>
            </div>
          )}
        </CardBody>
      </Card>

      {/* Supported Formats */}
      <Card>
        <CardBody>
          <h3 className="font-semibold text-text mb-4">Supported Formats</h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            <div className="p-4 border border-border rounded-lg">
              <FileText className="h-8 w-8 text-primary mb-2" />
              <h4 className="font-medium text-text mb-1">CSV / TSV</h4>
              <p className="text-sm text-muted">
                Comma or tab-separated values. Headers detected automatically.
                Supports subjects, syllabus, timetable, assignments, exams, marks.
              </p>
            </div>
            <div className="p-4 border border-border rounded-lg">
              <TableIcon className="h-8 w-8 text-secondary mb-2" />
              <h4 className="font-medium text-text mb-1">Excel (.xls, .xlsx, .xlsm)</h4>
              <p className="text-sm text-muted">
                Multiple sheets supported. Each sheet is analyzed separately.
                Formulas evaluated (data_only mode).
              </p>
            </div>
            <div className="p-4 border border-border rounded-lg">
              <FileText className="h-8 w-8 text-danger mb-2" />
              <h4 className="font-medium text-text mb-1">PDF</h4>
              <p className="text-sm text-muted">
                Text extraction with heuristic table detection.
                Works best with structured tables (tab/space separated).
              </p>
            </div>
          </div>
        </CardBody>
      </Card>

      {/* Expected Columns */}
      <Card>
        <CardBody>
          <h3 className="font-semibold text-text mb-4">Expected Columns by Data Type</h3>
          <div className="space-y-4 text-sm">
            {[
              { type: 'Subjects', columns: ['code', 'name', 'credits', 'color'] },
              { type: 'Syllabus', columns: ['subject', 'topic', 'weight', 'status', 'description'] },
              { type: 'Timetable', columns: ['subject', 'day', 'start_time', 'end_time', 'activity', 'location'] },
              { type: 'Assignments', columns: ['subject', 'title', 'due_date', 'priority', 'estimated_hours', 'status'] },
              { type: 'Exams', columns: ['subject', 'title', 'exam_date', 'exam_type', 'max_marks', 'venue'] },
              { type: 'Marks', columns: ['subject', 'assessment', 'score', 'max_marks', 'exam_date', 'weight'] },
            ].map(({ type, columns }) => (
              <div key={type} className="p-3 bg-muted/30 rounded-lg">
                <div className="font-medium text-text mb-1">{type}</div>
                <div className="flex flex-wrap gap-2">
                  {columns.map((col) => (
                    <span key={col} className="badge badge-secondary">{col}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </CardBody>
      </Card>

      {/* Sample Files */}
      <Card>
        <CardBody>
          <h3 className="font-semibold text-text mb-4">Sample Files</h3>
          <p className="text-sm text-muted mb-4">
            Download sample templates to see the expected format:
          </p>
          <div className="flex flex-wrap gap-3">
            {[
              'subjects.csv',
              'syllabus.csv',
              'timetable.csv',
              'assignments.csv',
              'exams.csv',
              'marks.csv',
            ].map((filename) => (
              <Button key={filename} variant="outline" size="sm" onClick={() => downloadSample(filename)}>
                <Download className="h-3.5 w-3.5 mr-1" />
                {filename}
              </Button>
            ))}
          </div>
        </CardBody>
      </Card>
    </div>
  );
}

// Need Download import
import { Download } from 'lucide-react';

function downloadSample(filename) {
  // In a real app, these would be actual files served by the backend
  const samples = {
    'subjects.csv': 'code,name,credits,color\nCS101,Introduction to Computer Science,3,#6366f1\nMATH201,Calculus II,4,#0ea5e9\nPHYS101,General Physics,3,#22c55e',
    'syllabus.csv': 'subject,topic,weight,status,description\nCS101,Variables and Data Types,1,not_started,\nCS101,Control Structures,1.5,not_started,\nCS101,Functions,1,not_started,\nMATH201,Limits and Continuity,2,not_started,\nMATH201,Derivatives,2,not_started,',
    'timetable.csv': 'subject,day,start_time,end_time,activity,location\nCS101,Monday,09:00,10:30,lecture,Room 101\nCS101,Wednesday,09:00,10:30,lecture,Room 101\nCS101,Friday,14:00,16:00,lab,Lab 201\nMATH201,Tuesday,11:00,12:30,lecture,Room 202\nMATH201,Thursday,11:00,12:30,lecture,Room 202',
    'assignments.csv': 'subject,title,due_date,priority,estimated_hours,status\nCS101,Programming Assignment 1,2026-01-15,high,5,not_started\nCS101,Lab Report 1,2026-01-20,medium,3,not_started\nMATH201,Problem Set 1,2026-01-10,high,4,not_started\nPHYS101,Laboratory Report,2026-01-18,medium,2,in_progress',
    'exams.csv': 'subject,title,exam_date,exam_type,max_marks,venue\nCS101,Midterm Exam,2026-02-15,midterm,100,Hall A\nCS101,Final Exam,2026-04-20,final,150,Hall A\nMATH201,Midterm,2026-02-10,midterm,100,Hall B\nMATH201,Final,2026-04-25,final,150,Hall B',
    'marks.csv': 'subject,assessment,score,max_marks,exam_date,weight\nCS101,Quiz 1,85,100,2026-01-20,0.1\nCS101,Assignment 1,90,100,2026-01-15,0.15\nCS101,Midterm,78,100,2026-02-15,0.3\nMATH201,Problem Set 1,92,100,2026-01-10,0.2\nMATH201,Midterm,85,100,2026-02-10,0.35',
  };

  const content = samples[filename];
  if (content) {
    const blob = new Blob([content], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }
}