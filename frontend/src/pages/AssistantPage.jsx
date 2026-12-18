import { useState, useEffect, useRef } from 'react';
import { Send, Bot, User, Copy, Check, AlertCircle, Info, Sparkles } from 'lucide-react';
import { Button } from '../components/ui/Button';
import { Card, CardBody } from '../components/ui/Card';
import { Input } from '../components/ui/Input';
import { chat, getSettings } from '../api';
import { clsx } from 'clsx';

export function AssistantPage() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [settings, setSettings] = useState(null);
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    loadSettings();
    // Add welcome message
    setMessages([
      {
        role: 'assistant',
        content: `Welcome to AcademicOS Assistant! I can help you with:

• **Study planning** - "Create a study plan for this week"
• **Performance analysis** - "How am I doing in Calculus?"
• **Schedule questions** - "What's due this week?"
• **Syllabus tracking** - "What's my progress in Physics?"
• **Marks calculation** - "What do I need on the final to get 80%?"

I have access to your academic data (subjects, marks, assignments, exams, syllabus, timetable). Ask me anything!

**Note**: Responses are generated based on your uploaded data. AI-generated recommendations are clearly labeled.`,
        source: 'system',
      },
    ]);
  }, []);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const loadSettings = async () => {
    try {
      const res = await getSettings();
      setSettings(res.settings);
    } catch (err) {
      console.error('Failed to load settings:', err);
    }
  };

  const handleSend = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage = input;
    setInput('');
    setLoading(true);

    // Add user message immediately
    setMessages(prev => [...prev, { role: 'user', content: userMessage, source: 'user' }]);

    try {
      const res = await chat({ message: userMessage });
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: res.response,
        source: res.source || 'ai',
        data: res.data,
      }]);
    } catch (err) {
      setMessages(prev => [...prev, {
        role: 'assistant',
        content: `Sorry, I encountered an error: ${err.message}`,
        source: 'error',
      }]);
    } finally {
      setLoading(false);
    }
  };

  const copyToClipboard = (text) => {
    navigator.clipboard.writeText(text);
  };

  const getSourceBadge = (source) => {
    switch (source) {
      case 'ai':
        return <span className="badge badge-primary"><Sparkles className="h-3 w-3 mr-1" /> AI Generated</span>;
      case 'local':
        return <span className="badge badge-secondary"><Info className="h-3 w-3 mr-1" /> Local Analysis</span>;
      case 'data':
        return <span className="badge badge-success"><Database className="h-3 w-3 mr-1" /> From Your Data</span>;
      case 'system':
        return <span className="badge badge-muted"><Bot className="h-3 w-3 mr-1" /> System</span>;
      case 'error':
        return <span className="badge badge-danger"><AlertCircle className="h-3 w-3 mr-1" /> Error</span>;
      default:
        return <span className="badge badge-muted">{source}</span>;
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="page-header flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="page-title">AI Assistant</h1>
          <p className="page-subtitle">Ask questions about your academic data and get personalized insights</p>
        </div>
        <div className="flex items-center gap-2">
          {settings?.llm_enabled && settings?.llm_api_key_set ? (
            <span className="badge badge-success"><Sparkles className="h-3 w-3 mr-1" /> LLM Connected</span>
          ) : (
            <span className="badge badge-warning"><AlertCircle className="h-3 w-3 mr-1" /> Local Mode</span>
          )}
        </div>
      </div>

      {/* Chat Area */}
      <Card className="flex-1 flex flex-col h-[calc(100vh-300px)] min-h-[500px]">
        <CardBody className="flex-1 p-4 overflow-y-auto space-y-6">
          {messages.map((message, index) => (
            <div key={index} className={clsx('flex gap-3', message.role === 'user' && 'justify-end')}>
              {/* Avatar */}
              <div className={clsx(
                'flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center text-sm font-medium',
                message.role === 'user' ? 'bg-primary text-white' : 'bg-muted text-muted'
              )}>
                {message.role === 'user' ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
              </div>

              {/* Message Bubble */}
              <div className={clsx(
                'max-w-[80%] rounded-2xl px-4 py-3',
                message.role === 'user'
                  ? 'bg-primary text-white rounded-br-md'
                  : 'bg-surface border border-border rounded-bl-md'
              )}>
                <div className="flex items-start justify-between gap-2">
                  <div className="prose prose-sm max-w-none {message.role === 'user' ? 'text-white' : 'text-text'}">
                    {message.content.split('\n').map((line, i) => (
                      <p key={i} className="whitespace-pre-wrap">{line}</p>
                    ))}
                  </div>
                  <div className="flex items-center gap-1 flex-shrink-0">
                    {message.source && getSourceBadge(message.source)}
                    {message.role === 'assistant' && (
                      <Button
                        variant="ghost"
                        size="sm"
                        className="p-1 h-6 w-6"
                        onClick={() => copyToClipboard(message.content)}
                        title="Copy"
                      >
                        <Copy className="h-3.5 w-3.5" />
                      </Button>
                    )}
                  </div>
                </div>

                {/* Data attribution */}
                {message.data && message.source !== 'ai' && (
                  <div className="mt-2 pt-2 border-t border-white/20 text-xs text-white/70">
                    <strong>Data source:</strong> {message.data.source || 'Your academic data'}
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex gap-3">
              <div className="w-8 h-8 rounded-full bg-muted flex items-center justify-center">
                <Bot className="h-4 w-4 text-muted animate-pulse" />
              </div>
              <div className="bg-surface border border-border rounded-2xl rounded-bl-md px-4 py-3 animate-pulse">
                <div className="flex gap-2">
                  <div className="h-4 bg-muted/50 rounded w-1/4" />
                  <div className="h-4 bg-muted/50 rounded w-1/2" />
                </div>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </CardBody>

        {/* Input Area */}
        <div className="border-t border-border p-4">
          <form onSubmit={handleSend} className="flex gap-3">
            <Input
              ref={inputRef}
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about your studies, schedule, performance..."
              className="flex-1"
              disabled={loading}
            />
            <Button type="submit" variant="primary" loading={loading} disabled={!input.trim() || loading}>
              <Send className="h-4 w-4" />
            </Button>
          </form>
          <p className="text-xs text-muted text-center mt-2">
            Your data stays private. AI responses are based on your uploaded academic information only.
          </p>
        </div>
      </Card>

      {/* Quick Actions */}
      <Card>
        <CardBody>
          <h3 className="font-semibold text-text mb-4">Quick Questions</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {[
              "What's my overall average?",
              "Which subjects need attention?",
              "Create a study plan for this week",
              "What assignments are due soon?",
              "Show my syllabus progress",
              "What do I need on the final for an A?",
              "How many study hours this week?",
              "When is my next exam?",
            ].map((q) => (
              <Button
                key={q}
                variant="outline"
                className="justify-start text-sm h-auto py-3"
                onClick={() => {
                  setInput(q);
                  inputRef.current?.focus();
                }}
              >
                {q}
              </Button>
            ))}
          </div>
        </CardBody>
      </Card>
    </div>
  );
}

// Need Database import
import { Database } from 'lucide-react';