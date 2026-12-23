import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { marked } from 'marked';
import DOMPurify from 'dompurify';
import * as api from './api';
import type {
  CaptureStatus,
  ChatMessage,
  ChatSessionSummary,
  DecisionItem,
  MeetingDetail,
  MeetingSummary,
  Requirement,
  RequirementChange,
  StatsData,
  TaskItem,
} from './api';

type Page = 'meetings' | 'requirements' | 'tasks' | 'chat';

const NAV: Array<{ id: Page; label: string; glyph: string }> = [
  { id: 'meetings', label: '会议', glyph: '◉' },
  { id: 'requirements', label: '需求', glyph: '◇' },
  { id: 'tasks', label: '任务', glyph: '✓' },
  { id: 'chat', label: '问答', glyph: '✳' },
];

const PAGE_TITLES: Record<Page, string> = {
  meetings: '会议室',
  requirements: '需求脉络',
  tasks: '行动项',
  chat: '问问会议',
};

const EMPTY_CAPTURE: CaptureStatus = { running: false, pid: null, returncode: null, events: [] };

function formatTime(seconds: number | null | undefined) {
  if (seconds === null || seconds === undefined) return '--:--';
  const total = Math.max(0, Math.round(Number(seconds)));
  const minutes = Math.floor(total / 60);
  const rest = total % 60;
  return `${String(minutes).padStart(2, '0')}:${String(rest).padStart(2, '0')}`;
}

function Markdown({ text }: { text: string }) {
  const html = DOMPurify.sanitize(marked.parse(text) as string);
  return <div className="markdown" dangerouslySetInnerHTML={{ __html: html }} />;
}

function Toast({ message, onClose }: { message: string; onClose: () => void }) {
  return (
    <div className="toast" role="status">
      <span>{message}</span>
      <button onClick={onClose} aria-label="关闭提示">×</button>
    </div>
  );
}

function Badge({ tone, children }: { tone: 'live' | 'mint' | 'amber' | 'quiet'; children: React.ReactNode }) {
  return <span className={`badge badge-${tone}`}>{children}</span>;
}

function EmptyState({ title, hint }: { title: string; hint: string }) {
  return (
    <div className="empty-state">
      <div className="empty-glyph">◌</div>
      <h3>{title}</h3>
      <p>{hint}</p>
    </div>
  );
}

function App() {
  const [page, setPage] = useState<Page>(() => {
    const query = new URLSearchParams(window.location.search).get('page');
    return query === 'requirements' || query === 'tasks' || query === 'chat' ? query : 'meetings';
  });
  const [selectedMeeting, setSelectedMeeting] = useState<string | null>(() => {
    const query = new URLSearchParams(window.location.search).get('meeting');
    return query || null;
  });
  const [meetings, setMeetings] = useState<MeetingSummary[]>([]);
  const [meetingsLoading, setMeetingsLoading] = useState(true);
  const [capture, setCapture] = useState<CaptureStatus>(EMPTY_CAPTURE);
  const [dateLabel] = useState(() => new Date().toLocaleDateString('zh-CN', { month: 'long', day: 'numeric' }));
  const wasRunning = useRef(false);

  const loadMeetings = useCallback(async () => {
    setMeetingsLoading(true);
    try {
      const data = await api.getMeetings();
      setMeetings(data.meetings || []);
    } finally {
      setMeetingsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMeetings();
  }, [loadMeetings]);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const data = await api.getCaptureStatus();
        if (alive) setCapture(data);
      } catch {
        /* capture API is optional while the user configures devices */
      }
    };
    load();
    const timer = window.setInterval(load, 2500);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  useEffect(() => {
    if (wasRunning.current && !capture.running) {
      window.setTimeout(loadMeetings, 1200);
    }
    wasRunning.current = capture.running;
  }, [capture.running, loadMeetings]);

  const navigate = (next: Page) => {
    setPage(next);
    setSelectedMeeting(null);
  };

  const startCapture = async (payload: { title: string; date: string }) => {
    const result = await api.startCapture(payload);
    setCapture(result.capture);
  };

  const stopCapture = async () => {
    const result = await api.stopCapture();
    setCapture(result.capture);
  };

  // The transcript is by far the heaviest part of a meeting. Load it only when
  // a meeting is opened; the list stays light and immediate.
  return (
    <div className="app-shell">
      <aside className="rail">
        <div className="rail-brand" aria-label="小会">
          <span>小</span>
          <span>会</span>
        </div>
        <nav className="rail-nav" aria-label="主导航">
          {NAV.map((item) => (
            <button
              key={item.id}
              className={`rail-item ${page === item.id ? 'is-active' : ''}`}
              onClick={() => navigate(item.id)}
            >
              <span className="rail-glyph" aria-hidden="true">{item.glyph}</span>
              <span>{item.label}</span>
            </button>
          ))}
        </nav>
        <div className="rail-foot">
          <span className={`signal-dot ${capture.running ? 'is-live' : ''}`} />
          <span>{capture.running ? '录音中' : '待命'}</span>
        </div>
      </aside>

      <div className="workspace">
        <header className="topbar">
          <div>
            <span className="topbar-date">{dateLabel}</span>
            <h1>{selectedMeeting && page === 'meetings' ? '会议纪要' : PAGE_TITLES[page]}</h1>
          </div>
          <div className="topbar-actions">
            {capture.running ? (
              <div className="recording-pill">
                <span className="rec-dot" />
                正在录音
                <button className="text-button" onClick={stopCapture}>停止</button>
              </div>
            ) : (
              <Badge tone="quiet">本地运行</Badge>
            )}
          </div>
        </header>

        <main className={selectedMeeting && page === 'meetings' ? 'main main-detail' : 'main'}>
          {page === 'meetings' && !selectedMeeting && (
            <MeetingsPage
              meetings={meetings}
              loading={meetingsLoading}
              onOpen={setSelectedMeeting}
              onStart={startCapture}
              onRefresh={loadMeetings}
              capture={capture}
            />
          )}
          {page === 'meetings' && selectedMeeting && (
            <MeetingDetail
              id={selectedMeeting}
              onBack={() => setSelectedMeeting(null)}
              onChanged={loadMeetings}
            />
          )}
          {page === 'requirements' && <RequirementsPage />}
          {page === 'tasks' && <TasksPage />}
          {page === 'chat' && <ChatPage />}
        </main>
      </div>
    </div>
  );
}

function MeetingsPage({
  meetings,
  loading,
  onOpen,
  onStart,
  onRefresh,
  capture,
}: {
  meetings: MeetingSummary[];
  loading: boolean;
  onOpen: (id: string) => void;
  onStart: (payload: { title: string; date: string }) => Promise<void>;
  onRefresh: () => Promise<void>;
  capture: CaptureStatus;
}) {
  const [query, setQuery] = useState('');
  const [showRecording, setShowRecording] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return meetings;
    return meetings.filter((m) => `${m.title} ${m.date}`.toLowerCase().includes(q));
  }, [meetings, query]);

  return (
    <section className="page">
      <div className="page-toolbar">
        <div className="page-actions">
          <button className="button button-quiet" onClick={onRefresh}>刷新</button>
          <button className="button button-quiet" onClick={() => setShowUpload(true)}>
            上传录音
          </button>
          <button className="button button-primary" onClick={() => setShowRecording(true)}>
            <span className="button-rec" /> 开始录音
          </button>
        </div>
      </div>

      <div className="session-band">
        <div className="session-band-main">
          <span className="band-label">会议记录</span>
          <strong>{meetings.length}</strong>
          <span className="band-caption">场会议已归档</span>
        </div>
        <div className="band-search">
          <label htmlFor="meeting-search">搜索</label>
          <input
            id="meeting-search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="标题或日期"
          />
        </div>
      </div>

      {loading ? (
        <div className="loading-list" aria-label="加载会议">
          <div className="skeleton" />
          <div className="skeleton" />
          <div className="skeleton" />
        </div>
      ) : filtered.length === 0 ? (
        <EmptyState
          title={meetings.length ? '没有匹配的会议' : '还没有会议'}
          hint={meetings.length ? '换一个标题或日期试试。' : '点右上角“上传录音”或“开始录音”，第一场会就会出现在这里。'}
        />
      ) : (
        <div className="meeting-list">
          {filtered.map((meeting, index) => (
            <button
              key={meeting.id}
              className="meeting-row"
              onClick={() => onOpen(meeting.id)}
              style={{ animationDelay: `${Math.min(index, 6) * 35}ms` }}
            >
              <span className="meeting-index">{String(index + 1).padStart(2, '0')}</span>
              <span className="meeting-main">
                <span className="meeting-title">{meeting.title || '未命名会议'}</span>
                <span className="meeting-meta">
                  <span>{meeting.date || '日期未记录'}</span>
                  <span className="meta-sep">/</span>
                  <span>{meeting.participants || 0} 位参会人</span>
                </span>
              </span>
              <span className="meeting-aside">
                {meeting.has_minutes ? <Badge tone="mint">已整理</Badge> : <Badge tone="amber">待整理</Badge>}
                <span className="row-arrow" aria-hidden="true">↗</span>
              </span>
            </button>
          ))}
        </div>
      )}

      {showRecording && (
        <RecordingModal
          onClose={() => setShowRecording(false)}
          onStart={async (payload) => {
            await onStart(payload);
            setShowRecording(false);
          }}
        />
      )}
      {showUpload && (
        <UploadModal
          onClose={() => setShowUpload(false)}
          onDone={async (meetingId) => {
            setShowUpload(false);
            await onRefresh();
            onOpen(meetingId);
          }}
        />
      )}
      {capture.running && <div className="recording-wash" aria-hidden="true" />}
    </section>
  );
}

function RecordingModal({
  onClose,
  onStart,
}: {
  onClose: () => void;
  onStart: (payload: { title: string; date: string }) => Promise<void>;
}) {
  const [title, setTitle] = useState('腾讯会议');
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const clean = title.trim();
    if (!clean) {
      setError('先给这场会一个标题。');
      return;
    }
    setBusy(true);
    setError('');
    try {
      await onStart({ title: clean, date });
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : '录音没有启动。');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <form className="modal" onSubmit={submit} onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head">
          <div>
            <span className="modal-kicker">新录音</span>
            <h2>下一场会，准备开始。</h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} aria-label="关闭">×</button>
        </div>
        <p className="modal-note">
          默认使用系统扬声器与麦克风，声音会现场写入本机会议库。结束后可在会议详情里生成纪要与待办。
        </p>
        <label className="field">
          <span>会议标题</span>
          <input value={title} onChange={(event) => setTitle(event.target.value)} autoFocus />
        </label>
        <label className="field">
          <span>日期</span>
          <input type="date" value={date} onChange={(event) => setDate(event.target.value)} />
        </label>
        {error && <div className="form-error">{error}</div>}
        <div className="modal-actions">
          <button type="button" className="button button-quiet" onClick={onClose}>先不录</button>
          <button type="submit" className="button button-primary" disabled={busy}>
            {busy ? '正在接入…' : '接入录音'}
          </button>
        </div>
      </form>
    </div>
  );
}

function UploadModal({
  onClose,
  onDone,
}: {
  onClose: () => void;
  onDone: (meetingId: string) => Promise<void>;
}) {
  const [title, setTitle] = useState('上传录音');
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [file, setFile] = useState<File | null>(null);
  const [autoGenerate, setAutoGenerate] = useState(true);
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');

  const chooseFile = (next: File | null) => {
    setFile(next);
    if (next && title === '上传录音') {
      setTitle(next.name.replace(/\.[^.]+$/, ''));
    }
  };

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!file) {
      setError('先选择一个音频文件。');
      return;
    }
    setBusy(true);
    setError('');
    try {
      setStatus('正在上传并转写…');
      const result = await api.uploadMeeting(file, title.trim() || '上传录音', date);
      if (autoGenerate) {
        setStatus('转写完成，正在生成纪要…');
        try {
          await api.compileMinutes(result.meeting_id);
        } catch {
          // The transcript is already stored; the user can retry generation
          // from the meeting page if the local model is busy.
        }
      }
      await onDone(result.meeting_id);
    } catch (exc) {
      setError(exc instanceof Error ? exc.message : '上传失败。');
    } finally {
      setBusy(false);
      setStatus('');
    }
  };

  return (
    <div className="modal-backdrop" onMouseDown={busy ? undefined : onClose}>
      <form className="modal" onSubmit={submit} onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head">
          <div>
            <span className="modal-kicker">上传录音</span>
            <h2>从一份录音开始。</h2>
          </div>
          <button type="button" className="icon-button" onClick={onClose} disabled={busy} aria-label="关闭">×</button>
        </div>
        <p className="modal-note">
          支持 wav、mp3、m4a、ogg、webm 等音频。转写在本机完成，随后可按勾选自动生成纪要。
        </p>
        <label className="field">
          <span>音频文件</span>
          <input
            type="file"
            accept="audio/*,.wav,.mp3,.m4a,.ogg,.flac,.webm,.mp4"
            onChange={(event) => chooseFile(event.target.files?.[0] || null)}
            disabled={busy}
          />
        </label>
        <label className="field">
          <span>会议标题</span>
          <input value={title} onChange={(event) => setTitle(event.target.value)} disabled={busy} />
        </label>
        <label className="field">
          <span>日期</span>
          <input type="date" value={date} onChange={(event) => setDate(event.target.value)} disabled={busy} />
        </label>
        <label className="check-field">
          <input type="checkbox" checked={autoGenerate} onChange={(event) => setAutoGenerate(event.target.checked)} disabled={busy} />
          <span>上传后自动生成纪要</span>
        </label>
        {status && <div className="form-status">{status}</div>}
        {error && <div className="form-error">{error}</div>}
        <div className="modal-actions">
          <button type="button" className="button button-quiet" onClick={onClose} disabled={busy}>取消</button>
          <button type="submit" className="button button-primary" disabled={busy || !file}>
            {busy ? '处理中…' : '上传并转写'}
          </button>
        </div>
      </form>
    </div>
  );
}

function MeetingDetail({
  id,
  onBack,
  onChanged,
}: {
  id: string;
  onBack: () => void;
  onChanged: () => Promise<void>;
}) {
  const [detail, setDetail] = useState<MeetingDetail | null>(null);
  const [stats, setStats] = useState<StatsData | null>(null);
  const [tab, setTab] = useState<'minutes' | 'transcript' | 'stats'>(() => {
    const query = new URLSearchParams(window.location.search).get('tab');
    return query === 'transcript' || query === 'stats' ? query : 'minutes';
  });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [notice, setNotice] = useState('');
  const [editingMinutes, setEditingMinutes] = useState(false);
  const [minutesDraft, setMinutesDraft] = useState('');
  const [speakerDrafts, setSpeakerDrafts] = useState<Record<string, { name: string; role: string }>>({});

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [nextDetail, nextStats] = await Promise.all([
        api.getMeeting(id),
        api.getStats(id).catch(() => null),
      ]);
      setDetail(nextDetail);
      setStats(nextStats);
    } catch (exc) {
      setNotice(exc instanceof Error ? exc.message : '会议加载失败');
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    load();
  }, [load]);

  const speakers = useMemo(() => {
    if (!detail) return [] as Array<{ speaker: string; name: string; role: string }>;
    const map = new Map<string, { speaker: string; name: string; role: string }>();
    for (const person of detail.meeting.participants) {
      map.set(person.speaker, { speaker: person.speaker, name: person.name || '', role: person.role || '' });
    }
    for (const segment of detail.meeting.segments) {
      if (!map.has(segment.speaker)) {
        map.set(segment.speaker, { speaker: segment.speaker, name: '', role: '' });
      }
    }
    return Array.from(map.values());
  }, [detail]);

  useEffect(() => {
    const next: Record<string, { name: string; role: string }> = {};
    for (const person of speakers) {
      next[person.speaker] = { name: person.name, role: person.role };
    }
    setSpeakerDrafts(next);
  }, [speakers]);

  const speakerNames = useMemo(() => {
    const names = new Map<string, string>();
    for (const person of detail?.meeting.participants || []) {
      if (person.name) names.set(person.speaker, person.name);
    }
    return names;
  }, [detail]);

  const run = async (label: string, action: () => Promise<string | void>) => {
    setBusy(label);
    setNotice('');
    try {
      const message = await action();
      if (message) setNotice(message);
      await load();
      await onChanged();
    } catch (exc) {
      setNotice(exc instanceof Error ? exc.message : '操作失败');
    } finally {
      setBusy('');
    }
  };

  if (loading && !detail) {
    return (
      <div className="detail-loading">
        <div className="skeleton skeleton-wide" />
        <div className="skeleton" />
        <div className="skeleton" />
      </div>
    );
  }

  if (!detail) {
    return <EmptyState title="找不到这场会议" hint={notice || '它可能已被移出会议库。'} />;
  }

  const minutes = detail.minutes_markdown || '';
  const currentMinutes = editingMinutes ? minutesDraft : minutes;
  const saveCurrentMinutes = () => run('save', async () => {
    const result = await api.saveMinutes(id, currentMinutes, true);
    if (result.status === 'saved') {
      setEditingMinutes(false);
      return '已保存纪要并导出 Word。';
    }
    return result.message || '保存未完成。';
  });
  const saveSpeakers = () => run('speakers', async () => {
    const changed = speakers.filter((person) => Boolean(speakerDrafts[person.speaker]?.name.trim()));
    await Promise.all(
      changed.map((person) => api.mapSpeaker(
        id,
        person.speaker,
        speakerDrafts[person.speaker]?.name.trim() || '',
        speakerDrafts[person.speaker]?.role.trim() || '',
      )),
    );
    return '参会人映射已保存。';
  });
  return (
    <div className="detail">
      {notice && <Toast message={notice} onClose={() => setNotice('')} />}
      <button className="back-button" onClick={onBack}>← 返回会议</button>
      <div className="detail-head">
        <div>
          <span className="detail-date">{detail.meeting.date || '日期未记录'}</span>
          <h2>{detail.meeting.title || '未命名会议'}</h2>
          <div className="detail-people">
            {detail.meeting.participants.length ? (
              detail.meeting.participants.map((person) => (
                <span key={`${person.speaker}-${person.name}`} className="person-chip">
                  {person.name || person.speaker}
                  {person.role ? ` · ${person.role}` : ''}
                </span>
              ))
            ) : (
              <span className="muted">还没有参会人映射</span>
            )}
          </div>
        </div>
        <div className="detail-actions">
          <button
            className="button button-quiet"
            disabled={!!busy}
            onClick={() => run('compile', async () => {
              setEditingMinutes(false);
              await api.compileMinutes(id);
              return '纪要已生成。';
            })}
          >
            {busy === 'compile' ? '正在整理…' : minutes ? '重新生成' : '生成纪要'}
          </button>
          <button
            className="button button-quiet"
            disabled={!currentMinutes || !!busy}
            onClick={saveCurrentMinutes}
          >
            {busy === 'save' ? '保存中…' : '保存并导出 Word'}
          </button>
          <button
            className="button button-primary"
            disabled={!minutes || !!busy || editingMinutes}
            onClick={() => run('export', async () => {
              const result = await api.exportMinutes(id, 'docx');
              return result.status === 'success' ? `Word 已导出：${result.path}` : result.path || '导出失败';
            })}
          >
            导出 Word
          </button>
        </div>
      </div>

      <div className="tabs" role="tablist">
        {[
          ['minutes', '纪要'],
          ['transcript', '转写'],
          ['stats', '发言统计'],
        ].map(([value, label]) => (
          <button
            key={value}
            role="tab"
            aria-selected={tab === value}
            className={`tab ${tab === value ? 'is-active' : ''}`}
            onClick={() => setTab(value as typeof tab)}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === 'minutes' && (
        <div className="panel">
          {minutes ? (
            <>
              <div className="panel-topline">
                <span className="panel-caption">会议纪要</span>
                {editingMinutes ? (
                  <span className="editor-note">正在编辑</span>
                ) : (
                  <button
                    type="button"
                    className="text-link"
                    onClick={() => {
                      setMinutesDraft(minutes);
                      setEditingMinutes(true);
                    }}
                  >
                    编辑
                  </button>
                )}
              </div>
              {editingMinutes ? (
                <>
                  <textarea
                    className="minutes-editor"
                    value={minutesDraft}
                    onChange={(event) => setMinutesDraft(event.target.value)}
                    spellCheck={false}
                  />
                  <div className="editor-actions">
                    <span>修改后点右上角“保存并导出 Word”。</span>
                    <button type="button" className="button button-quiet" onClick={() => setEditingMinutes(false)}>取消</button>
                  </div>
                </>
              ) : (
                <Markdown text={minutes} />
              )}
            </>
          ) : (
            <EmptyState title="还没有纪要" hint="点“生成纪要”，从这场会的转写里提炼结论、决策和行动项。" />
          )}
        </div>
      )}
      {tab === 'transcript' && (
        <div className="panel transcript-panel">
          <div className="panel-caption">原始转写 · {detail.meeting.segments.length} 段</div>
          {detail.meeting.segments.length === 0 ? (
            <EmptyState title="还没有转写" hint="录音结束后，转写会按段出现在这里。" />
          ) : (
            <div className="transcript-list">
              {detail.meeting.segments.map((segment, index) => (
                <article className="transcript-row" key={`${segment.start}-${index}`}>
                  <div className="transcript-time">{formatTime(segment.start)}</div>
                  <div className="transcript-body">
                    <span className="transcript-speaker">{speakerNames.get(segment.speaker) || segment.speaker || '未标注'}</span>
                    <p>{segment.text}</p>
                  </div>
                </article>
              ))}
            </div>
          )}
        </div>
      )}
      {tab === 'stats' && (
        <div className="panel">
          {speakers.length > 0 && (
            <div className="speaker-map">
              <div className="panel-topline">
                <span className="panel-caption">参会人映射</span>
                <button
                  type="button"
                  className="button button-quiet"
                  onClick={saveSpeakers}
                  disabled={busy === 'speakers'}
                >
                  {busy === 'speakers' ? '保存中…' : '保存参会人'}
                </button>
              </div>
              <div className="speaker-map-list">
                {speakers.map((person) => (
                  <div className="speaker-map-row" key={person.speaker}>
                    <span className="speaker-code">{person.speaker}</span>
                    <input
                      aria-label={`${person.speaker} 的姓名`}
                      placeholder="姓名"
                      value={speakerDrafts[person.speaker]?.name || ''}
                      onChange={(event) => setSpeakerDrafts((prev) => ({
                        ...prev,
                        [person.speaker]: { ...(prev[person.speaker] || { name: '', role: '' }), name: event.target.value },
                      }))}
                    />
                    <input
                      aria-label={`${person.speaker} 的职位`}
                      placeholder="职位"
                      value={speakerDrafts[person.speaker]?.role || ''}
                      onChange={(event) => setSpeakerDrafts((prev) => ({
                        ...prev,
                        [person.speaker]: { ...(prev[person.speaker] || { name: '', role: '' }), role: event.target.value },
                      }))}
                    />
                  </div>
                ))}
              </div>
            </div>
          )}
          {!stats || !stats.available ? (
            <EmptyState title="暂时没有统计" hint={stats?.reason || '转写里需要说话人和起止时间。'} />
          ) : (
            <div className="stats">
              <div className="stats-total">
                <span>总发言时长</span>
                <strong>{formatTime(stats.total_speaking_seconds)}</strong>
              </div>
              <div className="stat-list">
                {(stats.stats || []).map((item) => (
                  <div className="stat-row" key={item.speaker}>
                    <div className="stat-head">
                      <span>{item.name}</span>
                      <span className="stat-number">{item.speaking_count} 次 / {item.duration}</span>
                    </div>
                    <div className="stat-track">
                      <div className="stat-fill" style={{ width: `${Math.max(2, Math.round(item.ratio * 100))}%` }} />
                    </div>
                    <span className="stat-percent">{Math.round(item.ratio * 100)}%</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function RequirementsPage() {
  const [items, setItems] = useState<Requirement[]>([]);
  const [meetings, setMeetings] = useState<MeetingSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [meetingQuery, setMeetingQuery] = useState('');
  useEffect(() => {
    Promise.all([api.getRequirements(), api.getMeetings()])
      .then(([req, meetingData]) => {
        setItems(req.requirements || []);
        setMeetings(meetingData.meetings || []);
      })
      .finally(() => setLoading(false));
  }, []);
  const meetingTitles = useMemo(
    () => new Map(meetings.map((meeting) => [meeting.id, meeting.title])),
    [meetings],
  );
  const meetingDates = useMemo(
    () => new Map(meetings.map((meeting) => [meeting.id, meeting.date])),
    [meetings],
  );
  const requirementGroups = useMemo(() => {
    const groups = new Map<string, { meetingId: string; title: string; date: string; items: Requirement[] }>();
    for (const item of items) {
      const meetingId = item.first_seen || 'unknown';
      if (!groups.has(meetingId)) {
        groups.set(meetingId, {
          meetingId,
          title: meetingTitles.get(meetingId) || meetingId,
          date: meetingDates.get(meetingId) || '',
          items: [],
        });
      }
      groups.get(meetingId)!.items.push(item);
    }
    return Array.from(groups.values()).sort((a, b) => b.date.localeCompare(a.date));
  }, [items, meetingDates, meetingTitles]);
  const filteredGroups = useMemo(() => {
    const query = meetingQuery.trim().toLowerCase();
    if (!query) return requirementGroups;
    return requirementGroups.filter((group) => `${group.title} ${group.date}`.toLowerCase().includes(query));
  }, [meetingQuery, requirementGroups]);
  if (loading) return <div className="detail-loading"><div className="skeleton" /><div className="skeleton" /></div>;
  return (
    <section className="page">
      <div className="page-search">
        <input
          value={meetingQuery}
          onChange={(event) => setMeetingQuery(event.target.value)}
          placeholder="搜索会议标题或日期"
          aria-label="搜索会议"
        />
      </div>
      <div className="section-label">当前需求</div>
      {filteredGroups.length ? filteredGroups.map((group) => (
        <section className="meeting-group" key={group.meetingId}>
          <div className="meeting-group-head">
            <h3>{group.title}</h3>
            <span>{group.date}</span>
          </div>
          {group.items.map((item) => (
            <article className="requirement-row" key={item.id}>
              <div className="requirement-top">
                <div className="requirement-tags">
                  <Badge tone={item.status === 'done' ? 'mint' : item.status === 'cancelled' ? 'quiet' : 'amber'}>
                    {item.status === 'done' ? '已完成' : item.status === 'cancelled' ? '已取消' : '进行中'}
                  </Badge>
                  <span>{item.customer}</span>
                </div>
              </div>
              <h3>{item.summary}</h3>
              <details>
                <summary>查看变更历史</summary>
                {item.history.map((history, index) => (
                  <div className="history-row" key={`${history.meeting_id}-${index}`}>
                    <Badge tone={history.change === 'cancelled' ? 'quiet' : history.change === 'modified' ? 'amber' : 'mint'}>
                      {history.change}
                    </Badge>
                    <span>
                      {history.date} · {meetingTitles.get(history.meeting_id) || history.meeting_id}
                    </span>
                    <p>{history.evidence}</p>
                  </div>
                ))}
              </details>
            </article>
          ))}
        </section>
      )) : (
        <EmptyState
          title={items.length ? '没有匹配的会议' : '还没有需求'}
          hint={items.length ? '换一个会议标题或日期试试。' : '会议纪要生成后，需求会自动汇入这里。'}
        />
      )}
    </section>
  );
}

function TasksPage() {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [decisions, setDecisions] = useState<DecisionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [meetingQuery, setMeetingQuery] = useState('');
  useEffect(() => {
    Promise.all([api.getTasks(), api.getDecisions()])
      .then(([taskData, decisionData]) => {
        setTasks(taskData.tasks || []);
        setDecisions(decisionData.decisions || []);
      })
      .finally(() => setLoading(false));
  }, []);
  const meetingGroups = useMemo(() => {
    const groups = new Map<string, {
      meetingId: string;
      title: string;
      date: string;
      tasks: TaskItem[];
      decisions: DecisionItem[];
    }>();
    const ensure = (meetingId: string, title: string, date: string) => {
      if (!groups.has(meetingId)) {
        groups.set(meetingId, { meetingId, title: title || meetingId, date: date || '', tasks: [], decisions: [] });
      }
      return groups.get(meetingId)!;
    };
    for (const task of tasks) ensure(task.meeting_id, task.meeting_title, task.date).tasks.push(task);
    for (const decision of decisions) {
      ensure(decision.meeting_id, decision.meeting_title, decision.date).decisions.push(decision);
    }
    return Array.from(groups.values()).sort((a, b) => b.date.localeCompare(a.date));
  }, [tasks, decisions]);
  const filteredGroups = useMemo(() => {
    const query = meetingQuery.trim().toLowerCase();
    if (!query) return meetingGroups;
    return meetingGroups.filter((group) => `${group.title} ${group.date}`.toLowerCase().includes(query));
  }, [meetingGroups, meetingQuery]);
  if (loading) return <div className="detail-loading"><div className="skeleton" /><div className="skeleton" /></div>;
  return (
    <section className="page">
      <div className="page-search">
        <input
          value={meetingQuery}
          onChange={(event) => setMeetingQuery(event.target.value)}
          placeholder="搜索会议标题或日期"
          aria-label="搜索会议"
        />
      </div>
      {filteredGroups.length ? filteredGroups.map((group) => (
        <section className="meeting-group" key={group.meetingId}>
          <div className="meeting-group-head">
            <h3>{group.title}</h3>
            <span>{group.date}</span>
          </div>
          {group.tasks.length > 0 && (
            <>
              <div className="section-label">行动项</div>
              <div className="task-table">
                <div className="task-head">
                  <span>事项</span><span>负责人</span><span>期限</span>
                </div>
                {group.tasks.map((task) => (
                  <article className={`task-row ${task.status === 'done' ? 'is-done' : ''}`} key={task.id}>
                    <div>
                      <strong>{task.task}</strong><p>{task.evidence}</p>
                    </div>
                    <span>{task.owner}</span>
                    <span>{task.due}</span>
                  </article>
                ))}
              </div>
            </>
          )}
          {group.decisions.length > 0 && (
            <>
              <div className="section-label group-sub-label">已定决策</div>
              {group.decisions.map((decision, index) => (
                <article className="decision-row" key={`${decision.meeting_id}-${index}`}>
                  <span className="decision-mark">✦</span>
                  <div><strong>{decision.summary}</strong><p>{decision.evidence}</p></div>
                </article>
              ))}
            </>
          )}
        </section>
      )) : (
        <EmptyState
          title={meetingGroups.length ? '没有匹配的会议' : '还没有行动项或决策'}
          hint={meetingGroups.length ? '换一个会议标题或日期试试。' : '生成会议纪要时，会自动抽取行动项和已定决策。'}
        />
      )}
    </section>
  );
}

function ChatPage() {
  const [sessions, setSessions] = useState<ChatSessionSummary[]>([]);
  const [activeId, setActiveId] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingSessions, setLoadingSessions] = useState(true);
  const [loadingHistory, setLoadingHistory] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  const refreshSessions = useCallback(async () => {
    const data = await api.getChatSessions();
    setSessions(data.sessions || []);
    return data.sessions || [];
  }, []);

  const loadMessages = useCallback(async (id: string) => {
    setLoadingHistory(true);
    try {
      const data = await api.getChatSession(id);
      setMessages(data.session.messages || []);
      localStorage.setItem('cow_chat_session', id);
    } catch {
      setMessages([]);
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        let list = await refreshSessions();
        if (!list.length) {
          const created = await api.createChatSession();
          list = [created.session];
          if (alive) setSessions(list);
        }
        const saved = localStorage.getItem('cow_chat_session');
        const target = list.find((session) => session.id === saved) || list[0];
        if (target && alive) {
          setActiveId(target.id);
          await loadMessages(target.id);
        }
      } finally {
        if (alive) setLoadingSessions(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, [loadMessages, refreshSessions]);

  const selectSession = async (id: string) => {
    if (id === activeId) return;
    setActiveId(id);
    await loadMessages(id);
  };

  const newSession = async () => {
    const created = await api.createChatSession();
    setSessions((prev) => [created.session, ...prev]);
    setActiveId(created.session.id);
    setMessages([]);
    localStorage.setItem('cow_chat_session', created.session.id);
  };

  const deleteSession = async (id: string) => {
    if (!window.confirm('删除这个会话及其中全部消息？')) return;
    await api.deleteChatSession(id);
    const list = await refreshSessions();
    if (id === activeId) {
      let target = list[0];
      if (!target) {
        const created = await api.createChatSession();
        target = created.session;
        setSessions([created.session]);
      }
      setActiveId(target.id);
      await loadMessages(target.id);
    }
  };

  const send = async (text: string) => {
    const message = text.trim();
    if (!message || loading) return;
    let sessionId = activeId;
    if (!sessionId) {
      const created = await api.createChatSession();
      sessionId = created.session.id;
      setSessions((prev) => [created.session, ...prev]);
      setActiveId(sessionId);
      setMessages([]);
    }
    setMessages((prev) => [...prev, { role: 'user', content: message }]);
    setInput('');
    setLoading(true);
    try {
      const result = await api.chat(message, sessionId);
      setMessages((prev) => [...prev, { role: 'assistant', content: result.message || '没有返回内容。' }]);
      await refreshSessions();
    } catch (exc) {
      setMessages((prev) => [...prev, { role: 'assistant', content: exc instanceof Error ? exc.message : '请求失败。' }]);
      await refreshSessions();
    } finally {
      setLoading(false);
    }
  };

  const prompts = [
    '客户需求有哪些更新？',
    '上次会议定了哪些需求？',
    '王五有哪些任务？',
  ];
  return (
    <section className="chat-layout">
      <div className="chat-intro">
        <div className="session-head">
          <span className="section-label">会话</span>
          <button className="button button-quiet session-new" onClick={newSession}>＋ 新会话</button>
        </div>
        <div className="session-list">
          {loadingSessions && !sessions.length ? (
            <p className="muted session-empty">正在加载会话…</p>
          ) : sessions.length ? sessions.map((session) => (
            <div className={`session-item ${session.id === activeId ? 'is-active' : ''}`} key={session.id}>
              <button className="session-open" onClick={() => selectSession(session.id)}>
                <span className="session-title">{session.title || '新会话'}</span>
                <span className="session-meta">
                  {session.updated_at ? session.updated_at.replace('T', ' ').slice(5, 16) : ''}
                </span>
              </button>
              <button
                className="session-delete"
                aria-label="删除会话"
                title="删除会话"
                onClick={() => deleteSession(session.id)}
              >
                ×
              </button>
            </div>
          )) : <p className="muted session-empty">还没有会话。</p>}
        </div>
        <div className="prompt-list">
          {prompts.map((prompt) => (
            <button className="prompt-chip" key={prompt} onClick={() => send(prompt)} disabled={loading}>{prompt}</button>
          ))}
        </div>
      </div>
      <div className="chat-card">
        <div className="chat-scroll">
          {loadingHistory ? (
            <p className="thinking">正在加载会话<span>…</span></p>
          ) : messages.length === 0 ? (
            <div className="chat-empty">
              <strong>这个会话还没有消息。</strong>
              <span>可以问上次会议定了什么、谁负责什么、客户需求怎么变了。</span>
            </div>
          ) : messages.map((message, index) => (
            <div className={`message message-${message.role}`} key={`${message.created_at || index}-${index}`}>
              <span className="message-who">{message.role === 'user' ? '你' : '小会'}</span>
              {message.role === 'assistant' ? <Markdown text={message.content} /> : <p>{message.content}</p>}
            </div>
          ))}
          {loading && (
            <div className="message message-assistant">
              <span className="message-who">小会</span>
              <p className="thinking">正在翻会议记录<span>…</span></p>
            </div>
          )}
          <div ref={bottom} />
        </div>
        <form className="chat-compose" onSubmit={(event) => { event.preventDefault(); send(input); }}>
          <input
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="比如：客户这周改了哪些需求？"
            aria-label="输入问题"
          />
          <button className="button button-primary" type="submit" disabled={loading || !input.trim()}>发送</button>
        </form>
      </div>
    </section>
  );
}

export default App;
