import { useState, useEffect } from 'react';
import { Save, TestTube, Key, Database, Trash2, Download, Upload, AlertTriangle, CheckCircle, Loader2 } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { Input } from '../components/ui/Input';
import { Modal } from '../components/ui/Modal';
import { getSettings, updateSettings, testLLM, exportData, importData, clearAllData } from '../api';
import { clsx } from 'clsx';

export function SettingsPage() {
  const [settings, setSettings] = useState({
    study_hours_per_day: 3,
    default_target_marks: 70,
    weak_mark_threshold: 50,
    llm_base_url: '',
    llm_model: '',
    llm_api_key: '',
    llm_timeout: 30,
    llm_temperature: 0.7,
    llm_enabled: false,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [testingLLM, setTestingLLM] = useState(false);
  const [llmTestResult, setLLMTestResult] = useState(null);
  const [showClearDataModal, setShowClearDataModal] = useState(false);
  const [clearingData, setClearingData] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importFile, setImportFile] = useState(null);

  useEffect(() => {
    loadSettings();
  }, []);

  const loadSettings = async () => {
    try {
      const data = await api.getSettings();
      setSettings({
        study_hours_per_day: data.study_hours_per_day ?? 3,
        default_target_marks: data.default_target_marks ?? 70,
        weak_mark_threshold: data.weak_mark_threshold ?? 50,
        llm_base_url: data.llm_base_url ?? '',
        llm_model: data.llm_model ?? '',
        llm_api_key: data.llm_api_key ?? '',
        llm_timeout: data.llm_timeout ?? 30,
        llm_temperature: data.llm_temperature ?? 0.7,
        llm_enabled: data.llm_enabled ?? false,
      });
    } catch (err) {
      console.error('Failed to load settings:', err);
    } finally {
      setLoading(false);
    }
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const update = {
        study_hours_per_day: settings.study_hours_per_day,
        default_target_marks: settings.default_target_marks,
        weak_mark_threshold: settings.weak_mark_threshold,
        llm_base_url: settings.llm_base_url || undefined,
        llm_model: settings.llm_model || undefined,
        llm_api_key: settings.llm_api_key || undefined,
        llm_timeout: settings.llm_timeout,
        llm_temperature: settings.llm_temperature,
        llm_enabled: settings.llm_enabled,
      };
      await api.updateSettings(update);
      alert('Settings saved successfully!');
      loadSettings();
    } catch (err) {
      alert('Failed to save settings: ' + err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleTestLLM = async () => {
    if (!settings.llm_base_url || !settings.llm_model) {
      alert('Please configure LLM base URL and model first.');
      return;
    }
    setTestingLLM(true);
    setLLMTestResult(null);
    try {
      const req = {
        base_url: settings.llm_base_url,
        model: settings.llm_model,
        api_key: settings.llm_api_key || undefined,
      };
      const result = await api.testLLMConnection(req);
      setLLMTestResult(result);
    } catch (err) {
      setLLMTestResult({ ok: false, error: err.message });
    } finally {
      setTestingLLM(false);
    }
  };

  const handleExportData = async () => {
    setExporting(true);
    try {
      const blob = await api.exportData();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `academic-os-backup-${new Date().toISOString().split('T')[0]}.json`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      alert('Export failed: ' + err.message);
    } finally {
      setExporting(false);
    }
  };

  const handleImportData = async (file) => {
    setImporting(true);
    try {
      await api.importData(file);
      alert('Data imported successfully!');
      loadSettings();
    } catch (err) {
      alert('Import failed: ' + err.message);
    } finally {
      setImporting(false);
      setImportFile(null);
    }
  };

  const handleClearData = async () => {
    setClearingData(true);
    try {
      await api.clearAllData();
      alert('All data cleared successfully!');
      loadSettings();
      setShowClearDataModal(false);
    } catch (err) {
      alert('Failed to clear data: ' + err.message);
    } finally {
      setClearingData(false);
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="space-y-6 max-w-4xl">
      <div className="page-header">
        <div>
          <h1 className="page-title">Settings</h1>
          <p className="page-subtitle">Configure your AcademicOS preferences</p>
        </div>
      </div>

      {/* Study Preferences */}
      <Card>
        <CardBody>
          <h2 className="text-lg font-semibold text-text mb-4 flex items-center gap-2">
            <Database className="h-5 w-5 text-primary" />
            Study Preferences
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="form-label">Daily Study Hours</label>
              <Input
                type="number"
                min="1"
                max="12"
                value={settings.study_hours_per_day}
                onChange={(e) => setSettings({ ...settings, study_hours_per_day: parseInt(e.target.value) || 1 })}
              />
              <p className="form-hint">Hours allocated per day for study planning</p>
            </div>
            <div>
              <label className="form-label">Default Target Marks (%)</label>
              <Input
                type="number"
                min="0"
                max="100"
                value={settings.default_target_marks}
                onChange={(e) => setSettings({ ...settings, default_target_marks: parseInt(e.target.value) || 0 })}
              />
              <p className="form-hint">Target percentage for marks-required calculations</p>
            </div>
            <div>
              <label className="form-label">Weak Subject Threshold (%)</label>
              <Input
                type="number"
                min="0"
                max="100"
                value={settings.weak_mark_threshold}
                onChange={(e) => setSettings({ ...settings, weak_mark_threshold: parseInt(e.target.value) || 0 })}
              />
              <p className="form-hint">Subjects below this are flagged as weak</p>
            </div>
          </div>
        </CardBody>
      </Card>

      {/* LLM Configuration */}
      <Card>
        <CardBody>
          <h2 className="text-lg font-semibold text-text mb-4 flex items-center gap-2">
            <TestTube className="h-5 w-5 text-secondary" />
            AI Assistant (LLM) Configuration
          </h2>
          <p className="text-sm text-muted mb-4">
            Configure an OpenAI-compatible API endpoint. Leave blank to use local rule-based fallback.
          </p>
          <div className="space-y-4">
            <div>
              <label className="form-label">Base URL</label>
              <Input
                type="text"
                placeholder="https://api.openai.com/v1"
                value={settings.llm_base_url}
                onChange={(e) => setSettings({ ...settings, llm_base_url: e.target.value })}
              />
              <p className="form-hint">OpenAI-compatible API endpoint (e.g., https://api.openai.com/v1)</p>
            </div>
            <div>
              <label className="form-label">Model</label>
              <Input
                type="text"
                placeholder="gpt-4o-mini"
                value={settings.llm_model}
                onChange={(e) => setSettings({ ...settings, llm_model: e.target.value })}
              />
              <p className="form-hint">Model identifier (e.g., gpt-4o-mini, claude-3-haiku, llama-3.1-8b)</p>
            </div>
            <div>
              <label className="form-label">API Key</label>
              <Input
                type="password"
                placeholder="sk-... (optional if using local proxy)"
                value={settings.llm_api_key}
                onChange={(e) => setSettings({ ...settings, llm_api_key: e.target.value })}
              />
              <p className="form-hint">API key for authentication. Stored in database.</p>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="form-label">Timeout (seconds)</label>
                <Input
                  type="number"
                  min="5"
                  max="300"
                  value={settings.llm_timeout}
                  onChange={(e) => setSettings({ ...settings, llm_timeout: parseInt(e.target.value) || 30 })}
                />
              </div>
              <div>
                <label className="form-label">Temperature</label>
                <Input
                  type="number"
                  min="0"
                  max="2"
                  step="0.1"
                  value={settings.llm_temperature}
                  onChange={(e) => setSettings({ ...settings, llm_temperature: parseFloat(e.target.value) || 0.7 })}
                />
              </div>
            </div>
            <div className="flex items-center gap-3">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={settings.llm_enabled}
                  onChange={(e) => setSettings({ ...settings, llm_enabled: e.target.checked })}
                  className="w-4 h-4 rounded border-border text-primary focus:ring-primary"
                />
                <span className="text-sm text-text">Enable LLM-powered responses</span>
              </label>
              <Button variant="secondary" onClick={handleTestLLM} loading={testingLLM}>
                <Key className="h-4 w-4 mr-1" />
                Test Connection
              </Button>
            </div>
            {llmTestResult && (
              <div className={clsx(
                'p-3 rounded-lg text-sm',
                llmTestResult.ok ? 'bg-success/10 border border-success/20 text-success' : 'bg-danger/10 border border-danger/20 text-danger'
              )}>
                <div className="flex items-center gap-2">
                  {llmTestResult.ok ? (
                    <CheckCircle className="h-4 w-4" />
                  ) : (
                    <AlertTriangle className="h-4 w-4" />
                  )}
                  <span className="font-medium">
                    {llmTestResult.ok ? 'Connection Successful!' : 'Connection Failed'}
                  </span>
                </div>
                {llmTestResult.latency_ms && (
                  <p className="mt-1">Latency: {llmTestResult.latency_ms}ms</p>
                )}
                {llmTestResult.error && (
                  <p className="mt-1">Error: {llmTestResult.error}</p>
                )}
              </div>
            )}
          </div>
        </CardBody>
      </Card>

      {/* Data Management */}
      <Card>
        <CardBody>
          <h2 className="text-lg font-semibold text-text mb-4 flex items-center gap-2">
            <Database className="h-5 w-5 text-warning" />
            Data Management
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Button variant="outline" onClick={handleExportData} loading={exporting}>
              <Download className="h-4 w-4 mr-1" />
              Export All Data (JSON)
            </Button>
            <div className="relative">
              <Button variant="outline" onClick={() => document.getElementById('import-file')?.click()}>
                <Upload className="h-4 w-4 mr-1" />
                Import Data (JSON)
              </Button>
              <input
                id="import-file"
                type="file"
                accept=".json"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files[0];
                  if (file) {
                    setImportFile(file);
                    handleImportData(file);
                  }
                }}
              />
            </div>
          </div>
          <p className="text-sm text-muted mt-2">
            Export creates a complete backup of all your academic data. Import restores from a previously exported JSON file.
          </p>
        </CardBody>
      </Card>

      {/* Danger Zone */}
      <Card className="border-danger/30">
        <CardBody>
          <h2 className="text-lg font-semibold text-text mb-4 flex items-center gap-2">
            <AlertTriangle className="h-5 w-5 text-danger" />
            Danger Zone
          </h2>
          <p className="text-sm text-muted mb-4">
            These actions are irreversible. Please use with caution.
          </p>
          <Button
            variant="danger"
            onClick={() => setShowClearDataModal(true)}
            className="w-full md:w-auto"
          >
            <Trash2 className="h-4 w-4 mr-1" />
            Clear All Data
          </Button>
        </CardBody>
      </Card>

      {/* Save Button */}
      <div className="flex justify-end">
        <Button variant="primary" onClick={handleSave} loading={saving} size="lg">
          <Save className="h-4 w-4 mr-1" />
          Save Settings
        </Button>
      </div>

      {/* Clear Data Modal */}
      <Modal
        open={showClearDataModal}
        onClose={() => setShowClearDataModal(false)}
        title="Clear All Data"
        description="This will permanently delete ALL your academic data including subjects, syllabus, timetable, assignments, exams, marks, study sessions, and events. This action cannot be undone."
      >
        <div className="flex justify-end gap-3 pt-4">
          <Button variant="outline" onClick={() => setShowClearDataModal(false)}>
            Cancel
          </Button>
          <Button variant="danger" onClick={handleClearData} loading={clearingData}>
            <Trash2 className="h-4 w-4 mr-1" />
            Yes, Delete Everything
          </Button>
        </div>
      </Modal>
    </div>
  );
}