import { T, type Lang } from './i18n';
import { useCallback, useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import {
  Activity, AlertCircle, Box, BrainCircuit, Check, ChevronRight, CircleHelp,
  Clock3, Cpu, Database, Download, ExternalLink, Eye, FolderOpen, Gauge,
  Layers3, Link2, LoaderCircle, MemoryStick, Mic, Monitor, Plus, Power,
  RefreshCw, Send, Settings2, ShieldCheck, Trash2, WandSparkles, X,
} from 'lucide-react';

type Vitals = { cpu_percent: number; ram_percent: number; ram_used_gb: number; ram_total_gb: number; battery_percent: number | null; disk_percent: number; network_connected: boolean };
type BlenderStatus = { executable: string | null; ready: boolean; bridge: { connected?: boolean; blender_version?: string; error?: string } };
type MemoryItem = { id: number; content: string; category: string; created_at: string; pinned: number };
type ActivityItem = { id: number; event: string; level: string; created_at: string };

const API = 'http://127.0.0.1:8766';

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(payload.detail || payload.error || `Request failed (${response.status})`);
  return payload as T;
}

function timeLabel(value?: string) {
  if (!value) return '—';
  return new Date(value).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
}

export default function App() {
  const [lang, setLang]=useState<Lang>(()=>((localStorage.getItem("nebras_lang") as Lang)||"ar")); const t=T[lang]; const isAr=lang==="ar"; const toggleLang=()=>{const n:Lang=isAr?"en":"ar"; setLang(n); localStorage.setItem("nebras_lang",n); document.documentElement.dir=n==="ar"?"rtl":"ltr"; setPrompt(T[n].defaultPrompt); setChatReply(T[n].welcomeReply);}; const [page, setPage] = useState<'overview' | 'blender' | 'memory' | 'activity'>('overview');
  const [vitals, setVitals] = useState<Vitals | null>(null);
  const [clock, setClock] = useState({ time: '--:--:--', date: 'Connecting…', timezone: 'Local' });
  const [aiOnline, setAiOnline] = useState(false);
  const [aiModel, setAiModel] = useState('qwen3:8b');
  const [blender, setBlender] = useState<BlenderStatus | null>(null);
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [activity, setActivity] = useState<ActivityItem[]>([]);
  const [prompt, setPrompt] = useState('صمم غرفة مستقبلية صغيرة بإضاءة زرقاء سماوية، وأرضية، وأربعة جدران، وكاميرا، وإضاءة مساحية. احفظ الملف.');
  const [designBusy, setDesignBusy] = useState(false);
  const [busyAction, setBusyAction] = useState('');
  const [note, setNote] = useState('');
  const [search, setSearch] = useState('');
  const [chatText, setChatText] = useState('');
  const [chatReply, setChatReply] = useState('Welcome back, Sir. Blender Studio is ready when you are.');
  const [error, setError] = useState('');
  const [toast, setToast] = useState('');

  const refreshCore = useCallback(async () => {
    try {
      const [v, t, ai, b] = await Promise.all([
        api<Vitals>('/api/system/vitals'), api<typeof clock>('/api/system/time'),
        api<{ connected: boolean; default_model: string }>('/api/ai/status'),
        api<BlenderStatus>('/api/blender/status'),
      ]);
      setVitals(v); setClock(t); setAiOnline(ai.connected); setAiModel(ai.default_model); setBlender(b);
    } catch {
      setError('The local NEBRAS engine is not responding. Start the application backend or reopen NEBRAS.');
    }
  }, []);

  const refreshMemory = useCallback(async () => {
    try { const result = await api<{ items: MemoryItem[] }>(`/api/memory?q=${encodeURIComponent(search)}`); setMemories(result.items); }
    catch (e) { setError((e as Error).message); }
  }, [search]);

  const refreshActivity = useCallback(async () => {
    try { const result = await api<{ items: ActivityItem[] }>('/api/activity'); setActivity(result.items); }
    catch (e) { setError((e as Error).message); }
  }, []);

  useEffect(() => {
    void refreshCore();
    const id = window.setInterval(() => { void refreshCore(); }, 2500);
    return () => window.clearInterval(id);
  }, [refreshCore]);

  useEffect(() => { void refreshActivity(); }, [refreshActivity]);
  useEffect(() => { if (page === 'memory') void refreshMemory(); if (page === 'activity') void refreshActivity(); }, [page, refreshMemory, refreshActivity]);
  useEffect(() => {
    if (!toast) return;
    const id = window.setTimeout(() => setToast(''), 4200);
    return () => window.clearTimeout(id);
  }, [toast]);

  const doAction = async (name: string, path: string) => {
    setBusyAction(name); setError('');
    try {
      const result = await api<Record<string, unknown>>(path, { method: 'POST', body: '{}' });
      setToast(name === 'install' ? 'Bridge installed. Restart Blender to activate it.' : 'Blender launch requested.');
      if (name === 'install') setChatReply(`Bridge installed at ${String(result.addon_path || '')}. Restart Blender, then reconnect.`);
      await refreshCore();
    } catch (e) { setError((e as Error).message); }
    finally { setBusyAction(''); }
  };

  const createDesign = async () => {
    if (!prompt.trim()) return;
    setDesignBusy(true); setError(''); setChatReply('Translating your brief into a safe Blender scene plan…');
    try {
      const result = await api<{ summary: string; used_offline_template: boolean; result: { results: Array<Record<string, string>> } }>('/api/blender/design', {
        method: 'POST', body: JSON.stringify({ prompt }),
      });
      const saved = result.result.results.find((x) => x.filepath)?.filepath;
      setChatReply(`${result.summary}. ${result.used_offline_template ? 'Offline template used. ' : ''}${saved ? `Project saved: ${saved}` : 'Scene operations completed.'}`);
      setToast('Blender scene created successfully.');
      await refreshCore();
    } catch (e) { setError((e as Error).message); setChatReply('The design was not sent to Blender. Check the connection status and try again.'); }
    finally { setDesignBusy(false); }
  };

  const generateMeshFromImage = (file: File | undefined) => {
    if (!file) return;
    setDesignBusy(true); setError('');
    setChatReply('جاري تحويل الصورة إلى مجسم ثلاثي الأبعاد ناعم عبر TripoSR وإرساله إلى بلندر…');
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        const res = await api<{ mesh_path: string }>('/api/blender/generate-mesh', {
          method: 'POST',
          body: JSON.stringify({ name: file.name.slice(0, 120), image_base64: String(reader.result).split(',')[1] }),
        });
        setChatReply(`تم توليد واستيراد المجسم الناعم بنجاح: ${res.mesh_path}`);
        setToast('تم إدراج المجسم الناعم في بلندر!');
        await refreshCore();
      } catch (e) { setError((e as Error).message); }
      finally { setDesignBusy(false); }
    };
    reader.readAsDataURL(file);
  };

  const addImage = (file: File | undefined) => {
    if (!file) return;
    if (file.size > 10 * 1024 * 1024) { setError('الصورة أكبر من 10MB.'); return; }
    const reader = new FileReader();
    reader.onload = async () => {
      try {
        setToast('جاري قراءة الصورة…');
        await api('/api/memory/image', { method: 'POST', body: JSON.stringify({ name: file.name.slice(0, 120), image_base64: String(reader.result).split(',')[1] }) });
        setToast('تم حفظ وصف الصورة.'); await refreshMemory();
      } catch (e) { setError((e as Error).message); }
    };
    reader.readAsDataURL(file);
  };

  const saveNote = async () => {
    if (!note.trim()) return;
    try {
      await api('/api/memory', { method: 'POST', body: JSON.stringify({ content: note, category: 'note' }) });
      setNote(''); setToast('Memory saved locally.'); await refreshMemory(); await refreshActivity();
    } catch (e) { setError((e as Error).message); }
  };

  const deleteMemory = async (id: number) => {
    try { await api(`/api/memory/${id}`, { method: 'DELETE' }); await refreshMemory(); setToast('Memory deleted.'); }
    catch (e) { setError((e as Error).message); }
  };

  const sendChat = async () => {
    if (!chatText.trim()) return;
    const text = chatText; setChatText(''); setError(''); setChatReply('Thinking…');
    try { const result = await api<{ response: string }>('/api/chat', { method: 'POST', body: JSON.stringify({ message: text }) }); setChatReply(result.response); }
    catch (e) { setError((e as Error).message); setChatReply('AI is unavailable. Check that Ollama is installed and running.'); }
  };

  const pct = (n?: number) => `${Math.max(0, Math.min(100, n ?? 0)).toFixed(0)}%`;

  return (
    <div className="app-shell" dir={isAr?"rtl":"ltr"}>
      <header className="topbar">
        <div className="brand"><div className="brand-mark"><Layers3 size={25} /></div><div><b>NEBRAS | نبراس</b><small>CLICKLYTICS / PERSONAL AI SYSTEM</small></div></div>
        <nav className="main-nav">
          <button className={page === 'overview' ? 'active' : ''} onClick={() => setPage('overview')}><Monitor size={15}/> {t.overview}</button>
          <button className={page === 'blender' ? 'active' : ''} onClick={() => setPage('blender')}><Box size={15}/> {t.blender}</button>
          <button className={page === 'memory' ? 'active' : ''} onClick={() => setPage('memory')}><Database size={15}/> {t.memory}</button>
          <button className={page === 'activity' ? 'active' : ''} onClick={() => setPage('activity')}><Activity size={15}/> {t.activity}</button>
        </nav>
        <div className="top-actions"><button className="outline-btn" onClick={toggleLang}>{isAr?"English":"عربي"}</button><div className="top-status"><span className={`status-dot ${aiOnline ? 'on' : 'off'}`}></span>{aiOnline ? t.aiOn : t.aiOff}<button className="icon-btn" title="Refresh status" onClick={() => void refreshCore()}><RefreshCw size={16}/></button><label className="outline-btn" style={{cursor:"pointer"}}><Box size={15}/> مجسم ناعم من صورة<input type="file" accept="image/png,image/jpeg,image/webp" hidden disabled={designBusy || !blender?.ready} onChange={(e) => { generateMeshFromImage(e.target.files?.[0]); e.target.value = ""; }}/></label></div><div className="window-controls"><button title="Minimize" onClick={() => void window.nebrasDesktop?.minimize()}>−</button><button title="Maximize" onClick={() => void window.nebrasDesktop?.toggleMaximize()}>□</button><button title="Close" onClick={() => void window.nebrasDesktop?.close()}>×</button></div></div>
      </header>

      <main className="workspace">
        <aside className="left-col">
          <section className="panel vitals-panel">
            <div className="panel-title"><span><Activity size={15}/> {t.vitals}</span><em>LIVE</em></div>
            <Metric icon={<Cpu size={14}/>} name="CPU" value={pct(vitals?.cpu_percent)} percent={vitals?.cpu_percent}/>
            <Metric icon={<MemoryStick size={14}/>} name="RAM" value={pct(vitals?.ram_percent)} detail={vitals ? `${vitals.ram_used_gb} / ${vitals.ram_total_gb} GB` : '—'} percent={vitals?.ram_percent}/>
            <Metric icon={<Gauge size={14}/>} name="DISK" value={pct(vitals?.disk_percent)} percent={vitals?.disk_percent}/>
            <div className="small-row"><span>BATTERY</span><b>{vitals?.battery_percent == null ? 'Unavailable' : `${vitals.battery_percent}%`}</b></div>
          </section>
          <section className="panel mini-panel">
            <div className="panel-title"><span><Box size={15}/> {t.bLink}</span><span className={`tiny-pill ${blender?.ready ? 'good' : 'warn'}`}>{blender?.ready ? t.ready : t.notLinked}</span></div>
            <div className="mini-graphic"><div className="wire-cube"><span></span><span></span><span></span></div></div>
            <div className="muted-line">{blender?.bridge?.blender_version ? `Blender ${blender.bridge.blender_version}` : blender?.executable ? 'Blender detected' : 'Blender not detected'}</div>
            <button className="outline-btn full" onClick={() => setPage('blender')}>{t.openStudio} <ChevronRight size={14}/></button>
          </section>
        </aside>

        <section className="center-col">
          {page === 'blender' ? (
            <section className="panel main-panel blender-page">
              <div className="page-heading"><div><div className="eyebrow">CREATIVE WORKSPACE / 3D GENERATION</div><h1>BLENDER <span>STUDIO</span></h1><p>Describe a model, room, prop or scene. NEBRAS will prepare a structured scene and send it to Blender.</p></div><div className="heading-symbol"><Box size={30}/></div></div>
              <div className="connection-strip"><div><span className={`status-dot ${blender?.ready ? 'on' : 'off'}`}></span><b>{blender?.ready ? `Blender connected - ${blender.bridge?.blender_version || 'Bridge active'}` : 'Blender bridge disconnected'}</b><small>{blender?.executable || 'Install Blender 5.3.0 or newer, then install the NEBRAS bridge.'}</small></div><button className="icon-btn" onClick={() => void refreshCore()} title="Refresh connection"><RefreshCw size={16}/></button></div>
              {!blender?.ready && <div className="setup-box"><div className="setup-icon"><Link2 size={22}/></div><div><b>Connect Blender to NEBRAS</b><p>Install the NEBRAS Bridge add-on, open Blender and keep it running. Restart Blender after the first installation.</p><div className="button-row"><button className="primary-btn" disabled={!!busyAction} onClick={() => void doAction('install', '/api/blender/install-bridge')}>{busyAction === 'install' ? <LoaderCircle className="spin" size={16}/> : <Download size={16}/>} {t.installBridge}</button><button className="outline-btn" disabled={!!busyAction} onClick={() => void doAction('launch', '/api/blender/launch')}>{busyAction === 'launch' ? <LoaderCircle className="spin" size={16}/> : <ExternalLink size={16}/>} {t.launchBlender}</button></div></div></div>}
              <div className="prompt-head"><label htmlFor="design-prompt">{t.briefLabel}</label><span>TEXT OR VOICE INPUT / VOICE COMING IN A LATER BUILD</span></div>
              <textarea id="design-prompt" className="design-prompt" value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="Example: Create a low-poly fantasy tree with a stylized trunk, layered green foliage, a warm key light and a camera…" />
              <div className="prompt-tools"><div><span className="tool-chip"><ShieldCheck size={13}/> SAFE SCENE OPERATIONS</span><span className="tool-chip"><BrainCircuit size={13}/> {aiOnline ? aiModel : 'Offline templates only'}</span></div><button className="primary-btn generate-btn" disabled={designBusy || !blender?.ready || !prompt.trim()} onClick={() => void createDesign()}>{designBusy ? <LoaderCircle className="spin" size={16}/> : <WandSparkles size={16}/>} {t.generateBtn}</button></div>
              <div className="feature-grid">
                <Feature icon={<Box size={17}/>} title="Scene blockout" text="Create primitives, layouts and named objects."/>
                <Feature icon={<Layers3 size={17}/>} title="Materials" text="Assign base colors and simple PBR values."/>
                <Feature icon={<Eye size={17}/>} title="Presentation" text="Set camera, lighting and render settings."/>
                <Feature icon={<FolderOpen size={17}/>} title="Save project" text="Save editable .blend files to Documents/NEBRAS/Designs."/>
              </div>
              <div className="reply-card"><div className="reply-label"><BrainCircuit size={14}/> NEBRAS DESIGN REPORT</div><p>{chatReply}</p></div>
            </section>
          ) : page === 'memory' ? (
            <section className="panel main-panel memory-page">
              <div className="page-heading"><div><div className="eyebrow">LOCAL STORAGE / PERSONAL CONTEXT</div><h1>PERSONAL <span>MEMORY</span></h1><p>Notes are stored on this computer in a local SQLite database.</p></div><Database size={28} className="heading-symbol"/></div>
              <div className="note-box"><textarea value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note, preference or project detail…"/><div className="note-actions"><label className="outline-btn"><Plus size={15}/> إضافة صورة<input type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => { addImage(e.target.files?.[0]); e.target.value = ''; }}/></label><button className="primary-btn" onClick={() => void saveNote()} disabled={!note.trim()}><Plus size={15}/> {t.saveMem}</button></div></div>
              <div className="search-line"><input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search memories…"/><button className="icon-btn" onClick={() => void refreshMemory()}><RefreshCw size={15}/></button></div>
              <div className="memory-list">{memories.length ? memories.map((item) => <article className="memory-item" key={item.id}><div><p>{item.content}</p><small>{item.category.toUpperCase()} / {timeLabel(item.created_at)}</small></div><button className="icon-btn danger" title="Delete memory" onClick={() => void deleteMemory(item.id)}><Trash2 size={15}/></button></article>) : <div className="empty-state">No memories saved yet.</div>}</div>
            </section>
          ) : page === 'activity' ? (
            <section className="panel main-panel activity-page"><div className="page-heading"><div><div className="eyebrow">EVENT STREAM / LOCAL DIAGNOSTICS</div><h1>SYSTEM <span>ACTIVITY</span></h1><p>Events recorded by the local NEBRAS engine.</p></div><Activity size={28} className="heading-symbol"/></div><div className="activity-list">{activity.map((item) => <div className="activity-item" key={item.id}><span className={`log-dot ${item.level === 'error' ? 'bad' : ''}`}></span><time>{timeLabel(item.created_at)}</time><b>{item.event}</b></div>)}{!activity.length && <div className="empty-state">No activity recorded.</div>}</div><button className="outline-btn" onClick={() => void refreshActivity()}><RefreshCw size={14}/> Refresh activity</button></section>
          ) : (
            <section className="panel main-panel overview-page">
              <div className="overview-title"><div><div className="eyebrow">PERSONAL ARTIFICIAL INTELLIGENCE</div><h1>{t.welcome} <span>{t.sir}</span></h1><p>Systems are reporting in. What shall we create today?</p></div><span className="system-state"><i></i> {aiOnline ? 'AI ENGINE ONLINE' : 'AI ENGINE OFFLINE'}</span></div>
              <div className="core-display"><div className="core-rings"><div className="ring ring-a"></div><div className="ring ring-b"></div><div className="ring ring-c"></div><div className="core-logo"><Layers3 size={54}/></div></div><div className="core-caption">NEBRAS | نبراس <span>CREATIVE CORE</span></div></div>
              <div className="assistant-reply"><div className="reply-label"><BrainCircuit size={14}/> ASSISTANT</div><p>{chatReply}</p></div>
              <div className="quick-actions"><button onClick={() => setPage('blender')}><Box size={18}/><span><b>Blender Studio</b><small>Create 3D scenes with AI</small></span><ChevronRight size={15}/></button><button onClick={() => setPage('memory')}><Database size={18}/><span><b>Memory bank</b><small>Review local saved notes</small></span><ChevronRight size={15}/></button></div>
            </section>
          )}
        </section>

        <aside className="right-col">
          <section className="panel time-panel"><div className="panel-title"><span><Clock3 size={15}/> LOCAL TIME</span><small>{clock.timezone}</small></div><div className="clock-text">{clock.time.slice(0, 5)}<i>:{clock.time.slice(6, 8)}</i></div><div className="date-text">{clock.date}</div><div className="weather-placeholder"><div className="weather-orb"><Power size={17}/></div><div><b>{vitals?.network_connected ? 'Network available' : 'Offline'}</b><small>Weather provider not configured</small></div><ChevronRight size={16}/></div></section>
          <section className="panel log-panel"><div className="panel-title"><span><Activity size={15}/> RECENT EVENTS</span><button className="text-link" onClick={() => setPage('activity')}>VIEW ALL <ChevronRight size={13}/></button></div><div className="log-items">{activity.slice(0, 8).map((item) => <div className="log-item" key={item.id}><time>{timeLabel(item.created_at)}</time><span className={item.level === 'error' ? 'bad-text' : ''}>{item.event}</span></div>)}{!activity.length && <div className="muted-line">Waiting for local events…</div>}</div><button className="icon-btn refresh-log" title="Refresh events" onClick={() => void refreshActivity()}><RefreshCw size={14}/></button></section>
          <section className="panel engine-panel"><div className="panel-title"><span><BrainCircuit size={15}/> AI ENGINE</span><span className={`tiny-pill ${aiOnline ? 'good' : 'warn'}`}>{aiOnline ? 'ONLINE' : 'OFFLINE'}</span></div><b>{aiModel}</b><small>{aiOnline ? 'Local Ollama connection detected' : 'Start Ollama to enable prompt planning'}</small><div className="engine-foot"><ShieldCheck size={13}/> Local-first processing</div></section>
        </aside>
      </main>

      <footer className="commandbar"><button className="commands-btn" onClick={() => setPage('blender')}><WandSparkles size={16}/> {t.cmdCenter}</button><div className="command-input"><span className="prompt-mark">›_</span><input value={chatText} onChange={(e) => setChatText(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') void sendChat(); }} placeholder="Ask NEBRAS | نبراس or type a command…"/><button className="send-btn" onClick={() => void sendChat()} disabled={!chatText.trim()}><Send size={16}/></button></div><div className="footer-meta"><span><span className={`status-dot ${blender?.ready ? 'on' : 'off'}`}></span> BLENDER {blender?.ready ? 'LINKED' : 'OFFLINE'}</span><span><span className={`status-dot ${aiOnline ? 'on' : 'off'}`}></span> OLLAMA {aiOnline ? t.ready : 'OFFLINE'}</span></div></footer>
      {error && <div className="error-toast"><AlertCircle size={16}/><span>{error}</span><button onClick={() => setError('')}><X size={15}/></button></div>}
      {toast && <div className="success-toast"><Check size={15}/>{toast}</div>}
    </div>
  );
}

function Metric({ icon, name, value, detail, percent }: { icon: ReactNode; name: string; value: string; detail?: string; percent?: number }) {
  return <div className="metric"><div className="metric-line"><span className="metric-name">{icon}{name}{detail && <small>{detail}</small>}</span><b>{value}</b></div><div className="meter"><i style={{ width: `${Math.max(0, Math.min(100, percent || 0))}%` }} /></div></div>;
}

function Feature({ icon, title, text }: { icon: ReactNode; title: string; text: string }) {
  return <div className="feature"><span>{icon}</span><div><b>{title}</b><small>{text}</small></div></div>;
}
