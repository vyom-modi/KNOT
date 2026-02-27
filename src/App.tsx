import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Network, ChevronRight, Zap,
  User, Bot, Code2, Database, Search,
  CheckCircle2, Copy, Maximize2, RefreshCw,
  UploadCloud, FileText, X, Plus,
  FolderOpen, Trash2, MessageSquare, Loader2,
  Sparkles, ArrowUpRight, ChevronDown
} from 'lucide-react';
import ForceGraph2D from 'react-force-graph-2d';
import { motion, AnimatePresence } from 'framer-motion';

// --- Types ---
type Node = { id: string; group: number; label: string; val: number };
type Link = { source: string; target: string; label: string };
type GraphData = { nodes: Node[]; links: Link[] };
type Message = {
  id: string;
  role: 'user' | 'agent';
  content: string;
  code?: string;
  grounding?: string[];
  created_at?: string;
};
type Project = {
  id: string;
  name: string;
  description: string;
  created_at: string;
};

// --- API Helpers ---
const API_BASE = '/api';

async function apiCall(path: string, options: RequestInit = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers as any },
    ...options,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || 'API Error');
  }
  return res.json();
}

// --- Helpers ---
const roundRect = (ctx: CanvasRenderingContext2D, x: number, y: number, width: number, height: number, radius: number) => {
  ctx.beginPath();
  ctx.moveTo(x + radius, y);
  ctx.lineTo(x + width - radius, y);
  ctx.quadraticCurveTo(x + width, y, x + width, y + radius);
  ctx.lineTo(x + width, y + height - radius);
  ctx.quadraticCurveTo(x + width, y + height, x + width - radius, y + height);
  ctx.lineTo(x + radius, y + height);
  ctx.quadraticCurveTo(x, y + height, x, y + height - radius);
  ctx.lineTo(x, y + radius);
  ctx.quadraticCurveTo(x, y, x + radius, y);
  ctx.closePath();
};

const cn = (...classes: (string | undefined | false)[]) => classes.filter(Boolean).join(' ');

// --- Main App ---
export default function App() {
  // App state
  const [projects, setProjects] = useState<Project[]>([]);
  const [activeProject, setActiveProject] = useState<Project | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [showNewProject, setShowNewProject] = useState(false);
  const [newProjectName, setNewProjectName] = useState('');
  const [newProjectDesc, setNewProjectDesc] = useState('');

  // Graph & Chat
  const [graphData, setGraphData] = useState<GraphData>({ nodes: [], links: [] });
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [isProcessing, setIsProcessing] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [activeCode, setActiveCode] = useState<string | null>(null);
  const [highlightedNodes, setHighlightedNodes] = useState<Set<string>>(new Set());
  const [copied, setCopied] = useState(false);
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [uploadProgress, setUploadProgress] = useState<string>('');

  // Refs & Dimensions
  const graphRef = useRef<any>();
  const containerRef = useRef<HTMLDivElement>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dimensions, setDimensions] = useState({ width: 800, height: 600 });

  // ---- Load Projects on Mount ----
  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    setLoadingProjects(true);
    try {
      const data = await apiCall('/projects');
      setProjects(data);
    } catch (e: any) {
      console.error('Failed to load projects:', e);
    } finally {
      setLoadingProjects(false);
    }
  };

  // ---- When active project changes, load its data ----
  useEffect(() => {
    if (activeProject) {
      loadProjectData(activeProject.id);
    } else {
      setMessages([]);
      setGraphData({ nodes: [], links: [] });
      setActiveCode(null);
      setHighlightedNodes(new Set());
    }
  }, [activeProject?.id]);

  const loadProjectData = async (projectId: string) => {
    try {
      const [msgsData, graphRes] = await Promise.all([
        apiCall(`/projects/${projectId}/messages`),
        apiCall(`/projects/${projectId}/graph`),
      ]);
      setMessages(msgsData.map((m: any) => ({
        id: m.id,
        role: m.role,
        content: m.content,
        code: m.code || undefined,
        grounding: m.grounding?.length ? m.grounding : undefined,
        created_at: m.created_at,
      })));
      setGraphData(graphRes);

      // Zoom to fit after loading
      setTimeout(() => {
        if (graphRef.current) graphRef.current.zoomToFit(400, 50);
      }, 500);
    } catch (e: any) {
      console.error('Failed to load project data:', e);
    }
  };

  // ---- Responsive Graph Resizing ----
  useEffect(() => {
    const target = containerRef.current;
    if (!target) return;
    const observer = new ResizeObserver((entries) => {
      for (let entry of entries) {
        setDimensions({
          width: entry.contentRect.width,
          height: entry.contentRect.height,
        });
      }
    });
    observer.observe(target);
    return () => observer.unobserve(target);
  }, [activeProject]);

  // ---- Auto-scroll chat ----
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isProcessing, activeCode]);

  // ---- Actions ----

  const handleCreateProject = async () => {
    if (!newProjectName.trim()) return;
    try {
      const p = await apiCall('/projects', {
        method: 'POST',
        body: JSON.stringify({ name: newProjectName.trim(), description: newProjectDesc.trim() }),
      });
      setProjects(prev => [p, ...prev]);
      setActiveProject(p);
      setNewProjectName('');
      setNewProjectDesc('');
      setShowNewProject(false);
    } catch (e: any) {
      console.error('Failed to create project:', e);
      alert('Failed to create project: ' + e.message);
    }
  };

  const handleDeleteProject = async (projectId: string, e: React.MouseEvent) => {
    e.stopPropagation();
    if (!confirm('Delete this project and all its data?')) return;
    try {
      await apiCall(`/projects/${projectId}`, { method: 'DELETE' });
      setProjects(prev => prev.filter(p => p.id !== projectId));
      if (activeProject?.id === projectId) setActiveProject(null);
    } catch (err: any) {
      console.error('Failed to delete project:', err);
    }
  };

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file || !activeProject) return;

    setIsUploading(true);
    setUploadProgress('Uploading file...');

    try {
      const formData = new FormData();
      formData.append('file', file);

      setUploadProgress('Extracting entities with PydanticAI...');

      const res = await fetch(`${API_BASE}/projects/${activeProject.id}/upload`, {
        method: 'POST',
        body: formData,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: res.statusText }));
        throw new Error(err.detail || 'Upload failed');
      }

      const data = await res.json();

      setUploadProgress(`Extracted ${data.entities_extracted} entities, ${data.relationships_extracted} relationships`);

      // Reload project data
      await loadProjectData(activeProject.id);

      setTimeout(() => {
        setUploadProgress('');
        setIsUploading(false);
      }, 2000);

      // Zoom after new data
      setTimeout(() => {
        if (graphRef.current) graphRef.current.zoomToFit(400, 50);
      }, 1000);

    } catch (err: any) {
      console.error('Upload failed:', err);
      setUploadProgress(`Error: ${err.message}`);
      setTimeout(() => {
        setUploadProgress('');
        setIsUploading(false);
      }, 3000);
    }

    // Reset file input
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleCopyCode = () => {
    if (activeCode) {
      navigator.clipboard.writeText(activeCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  const handleResetGraph = () => {
    setHighlightedNodes(new Set());
    setActiveCode(null);
    if (graphRef.current) graphRef.current.zoomToFit(400, 50);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || isProcessing || !activeProject) return;

    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: input };
    setMessages(prev => [...prev, userMsg]);
    const query = input;
    setInput('');
    setIsProcessing(true);
    setActiveCode(null);
    setHighlightedNodes(new Set());

    try {
      const data = await apiCall(`/projects/${activeProject.id}/query`, {
        method: 'POST',
        body: JSON.stringify({ query }),
      });

      if (data.code_executed) {
        setActiveCode(data.code_executed);
      }

      const agentMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'agent',
        content: data.answer,
        code: data.code_executed || undefined,
        grounding: data.grounding_nodes?.length ? data.grounding_nodes : undefined,
      };
      setMessages(prev => [...prev, agentMsg]);

      if (data.grounding_nodes?.length) {
        setHighlightedNodes(new Set(data.grounding_nodes));

        // Smooth zoom to highlighted nodes after a short delay
        setTimeout(() => {
          if (graphRef.current && data.grounding_nodes.length > 0) {
            // Find the positions of highlighted nodes
            const gd = graphRef.current;
            const matchingNodes = graphData.nodes.filter((n: Node) => data.grounding_nodes.includes(n.id));
            if (matchingNodes.length === 1) {
              // Single node: center on it
              const node = gd.graphData().nodes.find((n: any) => n.id === matchingNodes[0].id);
              if (node && node.x !== undefined) {
                gd.centerAt(node.x, node.y, 800);
                gd.zoom(3, 800);
              }
            } else if (matchingNodes.length > 1) {
              // Multiple nodes: zoom to fit just those nodes with padding
              const nodes = gd.graphData().nodes.filter((n: any) => data.grounding_nodes.includes(n.id));
              const validNodes = nodes.filter((n: any) => n.x !== undefined);
              if (validNodes.length > 0) {
                const xs = validNodes.map((n: any) => n.x);
                const ys = validNodes.map((n: any) => n.y);
                const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
                const cy = (Math.min(...ys) + Math.max(...ys)) / 2;
                gd.centerAt(cx, cy, 800);
                gd.zoom(2.2, 800);
              }
            }
          }
        }, 300);
      }

      // Refresh graph in case new data was added
      const graphRes = await apiCall(`/projects/${activeProject.id}/graph`);
      setGraphData(graphRes);

    } catch (err: any) {
      const errorMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'agent',
        content: `⚠️ Query failed: ${err.message}. Make sure the backend is running.`,
      };
      setMessages(prev => [...prev, errorMsg]);
    } finally {
      setIsProcessing(false);
    }
  };

  // ---- No Active Project: Landing ----
  if (!activeProject) {
    return (
      <div className="flex h-screen w-full bg-[#050505] text-gray-300 font-sans overflow-hidden">
        {/* Sidebar */}
        <ProjectSidebar
          projects={projects}
          activeProject={null}
          onSelectProject={setActiveProject}
          onDeleteProject={handleDeleteProject}
          showNewProject={showNewProject}
          setShowNewProject={setShowNewProject}
          newProjectName={newProjectName}
          setNewProjectName={setNewProjectName}
          newProjectDesc={newProjectDesc}
          setNewProjectDesc={setNewProjectDesc}
          onCreateProject={handleCreateProject}
          loadingProjects={loadingProjects}
        />

        {/* Landing */}
        <div className="flex-1 flex items-center justify-center relative overflow-hidden">
          <div className="absolute inset-0 bg-[linear-gradient(to_right,#80808008_1px,transparent_1px),linear-gradient(to_bottom,#80808008_1px,transparent_1px)] bg-[size:32px_32px]"></div>

          {/* Radial glow */}
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-emerald-500/[0.02] rounded-full blur-3xl"></div>

          <motion.div
            initial={{ opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            className="relative z-10 text-center max-w-lg px-6"
          >
            <div className="w-20 h-20 rounded-2xl bg-gradient-to-br from-emerald-500/20 to-cyan-500/20 flex items-center justify-center border border-emerald-500/30 shadow-[0_0_40px_rgba(16,185,129,0.15)] mx-auto mb-8">
              <Network className="w-10 h-10 text-emerald-400" />
            </div>
            <h1 className="text-4xl font-bold text-white mb-3 tracking-tight">
              Project KNOT
            </h1>
            <p className="text-base text-gray-500 mb-8 leading-relaxed">
              Knowledge Network & Ontology Tracker.<br />
              Upload documents. Extract entities. Reason over graphs.
            </p>
            <button
              onClick={() => setShowNewProject(true)}
              className="inline-flex items-center gap-2 px-6 py-3 bg-emerald-500 hover:bg-emerald-600 text-white rounded-xl font-medium transition-all shadow-lg shadow-emerald-500/20 hover:shadow-emerald-500/30"
            >
              <Plus className="w-5 h-5" />
              New Project
            </button>
            {projects.length > 0 && (
              <p className="text-sm text-gray-600 mt-4">
                or select a project from the sidebar
              </p>
            )}
          </motion.div>
        </div>
      </div>
    );
  }

  // ---- Active Project: Main App ----
  return (
    <div className="flex h-screen w-full bg-[#050505] text-gray-300 font-sans overflow-hidden">
      {/* Sidebar */}
      <ProjectSidebar
        projects={projects}
        activeProject={activeProject}
        onSelectProject={setActiveProject}
        onDeleteProject={handleDeleteProject}
        showNewProject={showNewProject}
        setShowNewProject={setShowNewProject}
        newProjectName={newProjectName}
        setNewProjectName={setNewProjectName}
        newProjectDesc={newProjectDesc}
        setNewProjectDesc={setNewProjectDesc}
        onCreateProject={handleCreateProject}
        loadingProjects={loadingProjects}
      />

      {/* Chat Pane */}
      <div className="w-[440px] flex flex-col border-r border-white/5 bg-[#0a0a0a] z-20 shadow-2xl relative shrink-0">
        {/* Chat Header */}
        <div className="p-4 border-b border-white/5 flex items-center justify-between bg-black/40 backdrop-blur-md shrink-0">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-emerald-500/10 flex items-center justify-center border border-emerald-500/20 shadow-[0_0_15px_rgba(16,185,129,0.1)]">
              <Network className="w-5 h-5 text-emerald-400" />
            </div>
            <div>
              <h1 className="text-sm font-semibold text-white tracking-wide truncate max-w-[180px]">{activeProject.name}</h1>
              <p className="text-[10px] text-gray-500 font-mono uppercase tracking-widest">GraphRAG Observability</p>
            </div>
          </div>
          <div className="flex gap-2">
            {/* Upload button */}
            <input
              ref={fileInputRef}
              type="file"
              accept=".pdf,.txt,.csv,.json,.md"
              className="hidden"
              onChange={handleFileUpload}
            />
            <button
              onClick={() => fileInputRef.current?.click()}
              disabled={isUploading}
              className={cn(
                "px-3 py-1.5 rounded-lg text-[11px] font-mono flex items-center gap-1.5 transition-all border",
                isUploading
                  ? "bg-amber-500/10 border-amber-500/20 text-amber-400 cursor-wait"
                  : "bg-white/5 border-white/10 text-gray-400 hover:text-white hover:bg-white/10"
              )}
            >
              {isUploading ? (
                <><Loader2 className="w-3 h-3 animate-spin" /> Extracting...</>
              ) : (
                <><UploadCloud className="w-3.5 h-3.5" /> Upload</>
              )}
            </button>
            <div className="px-2.5 py-1 rounded-md bg-white/5 border border-white/10 text-[10px] font-mono flex items-center gap-1.5 text-gray-400">
              <span className="relative flex h-2 w-2">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
              </span>
              Live
            </div>
          </div>
        </div>

        {/* Upload Progress */}
        <AnimatePresence>
          {uploadProgress && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="border-b border-white/5 overflow-hidden"
            >
              <div className="px-4 py-3 bg-amber-500/5 flex items-center gap-2">
                <Loader2 className="w-3.5 h-3.5 text-amber-400 animate-spin" />
                <span className="text-xs text-amber-400 font-mono">{uploadProgress}</span>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Chat Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-5 scroll-smooth">
          {messages.length === 0 && (
            <div className="flex flex-col items-center justify-center h-full text-center opacity-40">
              <Sparkles className="w-10 h-10 mb-4 text-emerald-500/50" />
              <p className="text-sm text-gray-500 mb-1">No data yet</p>
              <p className="text-xs text-gray-600">Upload a document to get started</p>
            </div>
          )}

          <AnimatePresence initial={false}>
            {messages.map((msg) => (
              <motion.div
                initial={{ opacity: 0, y: 10, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                key={msg.id}
                className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}
              >
                {/* Avatar */}
                <div className={cn(
                  "w-8 h-8 rounded-full flex items-center justify-center shrink-0 border",
                  msg.role === 'user'
                    ? 'bg-blue-500/10 border-blue-500/20 text-blue-400'
                    : 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
                )}>
                  {msg.role === 'user' ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                </div>

                {/* Content */}
                <div className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'} max-w-[85%]`}>
                  <div className={cn(
                    "p-3.5 rounded-2xl text-sm leading-relaxed shadow-sm whitespace-pre-wrap",
                    msg.role === 'user'
                      ? 'bg-blue-600 text-white rounded-tr-sm'
                      : 'bg-[#141414] border border-white/5 text-gray-300 rounded-tl-sm'
                  )}>
                    {msg.content}
                  </div>

                  {/* Grounding */}
                  {msg.grounding && msg.grounding.length > 0 && (
                    <motion.div
                      initial={{ opacity: 0, height: 0 }}
                      animate={{ opacity: 1, height: 'auto' }}
                      className="mt-2 w-full bg-[#0f0f0f] border border-white/5 rounded-xl p-3 shadow-inner"
                    >
                      <div className="text-[10px] font-mono text-gray-500 mb-2 flex items-center gap-1.5 uppercase tracking-wider">
                        <Database className="w-3 h-3 text-emerald-500" /> Grounding Evidence
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {msg.grounding.map(g => (
                          <span
                            key={g}
                            onClick={() => setHighlightedNodes(new Set(msg.grounding))}
                            className="px-2 py-1 rounded-md bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 text-[10px] font-mono shadow-sm cursor-pointer hover:bg-emerald-500/20 transition-colors"
                          >
                            {g}
                          </span>
                        ))}
                      </div>
                    </motion.div>
                  )}

                  {/* Code toggle */}
                  {msg.code && (
                    <button
                      onClick={() => setActiveCode(activeCode === msg.code ? null : msg.code!)}
                      className="mt-1.5 text-[10px] font-mono text-gray-500 hover:text-amber-400 flex items-center gap-1 transition-colors"
                    >
                      <Code2 className="w-3 h-3" />
                      {activeCode === msg.code ? 'Hide code' : 'View execution log'}
                    </button>
                  )}
                </div>
              </motion.div>
            ))}

            {/* Processing indicator */}
            {isProcessing && (
              <motion.div
                key="processing-indicator"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
                className="flex gap-3"
              >
                <div className="w-8 h-8 rounded-full bg-amber-500/10 border border-amber-500/20 text-amber-400 flex items-center justify-center shrink-0">
                  <Zap className="w-4 h-4 animate-pulse" />
                </div>
                <div className="flex items-center gap-2 text-xs font-mono text-amber-500/80 bg-amber-500/5 px-4 py-2.5 rounded-2xl rounded-tl-sm border border-amber-500/10">
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  SmolAgent is reasoning<span className="animate-pulse">...</span>
                </div>
              </motion.div>
            )}
            <div ref={messagesEndRef} />
          </AnimatePresence>
        </div>

        {/* Code Execution Log */}
        <AnimatePresence>
          {activeCode && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="border-t border-white/5 bg-[#0a0a0a] overflow-hidden shrink-0 shadow-[0_-10px_30px_rgba(0,0,0,0.5)] z-10"
            >
              <div className="p-2.5 border-b border-white/5 flex items-center justify-between bg-[#111]">
                <div className="flex items-center gap-2">
                  <div className="flex gap-1.5 ml-1">
                    <div className="w-2.5 h-2.5 rounded-full bg-red-500/80"></div>
                    <div className="w-2.5 h-2.5 rounded-full bg-amber-500/80"></div>
                    <div className="w-2.5 h-2.5 rounded-full bg-green-500/80"></div>
                  </div>
                  <div className="text-[10px] font-mono text-gray-400 ml-2 flex items-center gap-1.5 uppercase tracking-widest">
                    <Code2 className="w-3 h-3 text-amber-500" /> Agent Execution Log
                  </div>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    onClick={handleCopyCode}
                    className="text-[10px] font-mono text-gray-500 hover:text-white flex items-center gap-1 px-2 py-1 rounded hover:bg-white/10 transition-colors"
                  >
                    {copied ? <CheckCircle2 className="w-3 h-3 text-emerald-500" /> : <Copy className="w-3 h-3" />}
                    {copied ? 'Copied' : 'Copy'}
                  </button>
                  <button
                    onClick={() => setActiveCode(null)}
                    className="text-gray-500 hover:text-white px-1.5 py-1 rounded hover:bg-white/10 transition-colors"
                  >
                    <X className="w-3 h-3" />
                  </button>
                </div>
              </div>
              <pre className="p-4 text-[11px] font-mono text-emerald-400/90 overflow-x-auto max-h-[180px] overflow-y-auto bg-[#050505]">
                <code>{activeCode}</code>
              </pre>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Input */}
        <div className="p-4 border-t border-white/5 bg-[#0a0a0a] shrink-0">
          <form onSubmit={handleSubmit} className="relative flex items-center">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask the graph..."
              className="w-full bg-[#141414] border border-white/10 rounded-xl pl-4 pr-12 py-3.5 text-sm focus:outline-none focus:border-emerald-500/50 focus:ring-1 focus:ring-emerald-500/50 transition-all placeholder:text-gray-600 shadow-inner"
              disabled={isProcessing}
            />
            <button
              type="submit"
              disabled={!input.trim() || isProcessing}
              className="absolute right-2 w-9 h-9 flex items-center justify-center rounded-lg bg-emerald-500 text-white hover:bg-emerald-600 disabled:opacity-30 disabled:bg-white/10 disabled:text-gray-500 transition-all shadow-md"
            >
              <ChevronRight className="w-5 h-5" />
            </button>
          </form>
        </div>
      </div>

      {/* Graph Pane */}
      <div className="flex-1 relative bg-[#020202]" ref={containerRef}>
        {/* Stats overlay */}
        <div className="absolute top-4 left-4 z-10 flex flex-col gap-2 pointer-events-none">
          <div className="px-3 py-2 rounded-xl bg-black/50 border border-white/10 backdrop-blur-md flex items-center gap-3 text-xs font-mono shadow-lg">
            <div className="flex items-center gap-1.5">
              <Database className="w-3.5 h-3.5 text-blue-400" />
              <span className="text-gray-300">Nodes: <span className="text-white font-semibold">{graphData.nodes.length}</span></span>
            </div>
            <div className="w-px h-3 bg-white/20"></div>
            <div className="flex items-center gap-1.5">
              <Search className="w-3.5 h-3.5 text-purple-400" />
              <span className="text-gray-300">Edges: <span className="text-white font-semibold">{graphData.links.length}</span></span>
            </div>
          </div>
        </div>

        {/* Controls */}
        <div className="absolute top-4 right-4 z-10 flex gap-2">
          <button
            onClick={handleResetGraph}
            className="p-2 rounded-xl bg-black/50 border border-white/10 backdrop-blur-md text-gray-400 hover:text-white hover:bg-white/10 transition-all shadow-lg"
            title="Reset View"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
          <button
            onClick={() => graphRef.current?.zoomToFit(400, 50)}
            className="p-2 rounded-xl bg-black/50 border border-white/10 backdrop-blur-md text-gray-400 hover:text-white hover:bg-white/10 transition-all shadow-lg"
            title="Fit to Screen"
          >
            <Maximize2 className="w-4 h-4" />
          </button>
        </div>

        {/* Legend */}
        <div className="absolute bottom-4 right-4 z-10 bg-black/60 border border-white/10 rounded-xl p-3 backdrop-blur-md shadow-xl pointer-events-none">
          <h3 className="text-[10px] font-mono text-gray-500 uppercase tracking-widest mb-3 border-b border-white/10 pb-2">Ontology Legend</h3>
          <div className="space-y-2 text-xs font-mono text-gray-300">
            <div className="flex items-center gap-2"><div className="w-2.5 h-2.5 rounded-full bg-blue-500 shadow-[0_0_8px_rgba(59,130,246,0.6)]"></div> Project/Company</div>
            <div className="flex items-center gap-2"><div className="w-2.5 h-2.5 rounded-full bg-purple-500 shadow-[0_0_8px_rgba(168,85,247,0.6)]"></div> Person</div>
            <div className="flex items-center gap-2"><div className="w-2.5 h-2.5 rounded-full bg-amber-500 shadow-[0_0_8px_rgba(245,158,11,0.6)]"></div> Tech/Source</div>
            <div className="flex items-center gap-2"><div className="w-2.5 h-2.5 rounded-full bg-red-500 shadow-[0_0_8px_rgba(239,68,68,0.6)]"></div> Issue/Event</div>
            <div className="flex items-center gap-2"><div className="w-2.5 h-2.5 rounded-full bg-teal-500 shadow-[0_0_8px_rgba(20,184,166,0.6)]"></div> Location</div>
            <div className="flex items-center gap-2"><div className="w-2.5 h-2.5 rounded-full bg-gray-500 shadow-[0_0_8px_rgba(107,114,128,0.6)]"></div> Other</div>
          </div>
        </div>

        {/* Empty state */}
        {graphData.nodes.length === 0 && (
          <div className="absolute inset-0 flex items-center justify-center z-5">
            <div className="text-center opacity-30">
              <Network className="w-16 h-16 mx-auto mb-4 text-gray-600" />
              <p className="text-sm text-gray-500">Upload documents to build your knowledge graph</p>
            </div>
          </div>
        )}

        <ForceGraph2D
          ref={graphRef}
          width={dimensions.width}
          height={dimensions.height}
          graphData={graphData}
          nodeLabel="label"
          nodeRelSize={6}
          backgroundColor="#020202"
          linkColor={(link: any) => {
            const srcId = typeof link.source === 'object' ? link.source.id : link.source;
            const tgtId = typeof link.target === 'object' ? link.target.id : link.target;
            const srcHighlighted = highlightedNodes.has(srcId);
            const tgtHighlighted = highlightedNodes.has(tgtId);
            if (srcHighlighted && tgtHighlighted) {
              return 'rgba(16, 185, 129, 0.9)'; // Both endpoints highlighted: neon green
            }
            if (srcHighlighted || tgtHighlighted) {
              return 'rgba(6, 182, 212, 0.5)'; // One endpoint highlighted: cyan glow
            }
            return highlightedNodes.size > 0
              ? 'rgba(255,255,255,0.06)' // Dim non-relevant edges when highlighting active
              : 'rgba(255,255,255,0.25)'; // Default: clearly visible
          }}
          linkWidth={(link: any) => {
            const srcId = typeof link.source === 'object' ? link.source.id : link.source;
            const tgtId = typeof link.target === 'object' ? link.target.id : link.target;
            const srcHighlighted = highlightedNodes.has(srcId);
            const tgtHighlighted = highlightedNodes.has(tgtId);
            if (srcHighlighted && tgtHighlighted) return 3;
            if (srcHighlighted || tgtHighlighted) return 2;
            return highlightedNodes.size > 0 ? 0.5 : 1.2;
          }}
          linkDirectionalArrowLength={5}
          linkDirectionalArrowRelPos={1}
          linkDirectionalParticles={(link: any) => {
            const srcId = typeof link.source === 'object' ? link.source.id : link.source;
            const tgtId = typeof link.target === 'object' ? link.target.id : link.target;
            if (highlightedNodes.has(srcId) && highlightedNodes.has(tgtId)) return 4;
            if (highlightedNodes.has(srcId) || highlightedNodes.has(tgtId)) return 2;
            return 0;
          }}
          linkDirectionalParticleWidth={2.5}
          linkDirectionalParticleSpeed={0.012}
          linkDirectionalParticleColor={(link: any) => {
            const srcId = typeof link.source === 'object' ? link.source.id : link.source;
            const tgtId = typeof link.target === 'object' ? link.target.id : link.target;
            if (highlightedNodes.has(srcId) && highlightedNodes.has(tgtId)) return '#10b981';
            return '#06b6d4';
          }}
          nodeCanvasObject={(node: any, ctx, globalScale) => {
            const label = node.label;
            const fontSize = 12 / globalScale;
            ctx.font = `500 ${fontSize}px "Inter", sans-serif`;
            const textWidth = ctx.measureText(label).width;
            const paddingX = fontSize * 0.8;
            const paddingY = fontSize * 0.5;
            const bckgWidth = textWidth + paddingX * 2;
            const bckgHeight = fontSize + paddingY * 2;

            let bgColor = '#333';
            let textColor = '#e5e5e5';
            let borderColor = 'transparent';
            let glowColor = '';

            if (highlightedNodes.has(node.id)) {
              bgColor = 'rgba(16, 185, 129, 0.15)';
              textColor = '#10b981';
              borderColor = '#10b981';
              glowColor = 'rgba(16, 185, 129, 0.3)';
            } else {
              const colors: Record<number, { bg: string; border: string }> = {
                1: { bg: 'rgba(59, 130, 246, 0.2)', border: 'rgba(59, 130, 246, 0.5)' },
                2: { bg: 'rgba(168, 85, 247, 0.2)', border: 'rgba(168, 85, 247, 0.5)' },
                3: { bg: 'rgba(245, 158, 11, 0.2)', border: 'rgba(245, 158, 11, 0.5)' },
                4: { bg: 'rgba(239, 68, 68, 0.2)', border: 'rgba(239, 68, 68, 0.5)' },
                5: { bg: 'rgba(20, 184, 166, 0.2)', border: 'rgba(20, 184, 166, 0.5)' },
                6: { bg: 'rgba(107, 114, 128, 0.2)', border: 'rgba(107, 114, 128, 0.5)' },
              };
              const c = colors[node.group] || colors[6];
              bgColor = c.bg;
              borderColor = c.border;
            }

            // Glow effect for highlighted
            if (glowColor) {
              ctx.shadowColor = glowColor;
              ctx.shadowBlur = 12;
            }

            ctx.fillStyle = bgColor;
            roundRect(ctx, node.x - bckgWidth / 2, node.y - bckgHeight / 2, bckgWidth, bckgHeight, bckgHeight / 2);
            ctx.fill();

            ctx.shadowBlur = 0;

            ctx.strokeStyle = borderColor;
            ctx.lineWidth = 1.5 / globalScale;
            ctx.stroke();

            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillStyle = textColor;
            ctx.fillText(label, node.x, node.y);

            node.__bckgDimensions = [bckgWidth, bckgHeight];
          }}
          nodePointerAreaPaint={(node: any, color, ctx) => {
            ctx.fillStyle = color;
            const bckgDimensions = node.__bckgDimensions;
            if (bckgDimensions) {
              roundRect(ctx, node.x - bckgDimensions[0] / 2, node.y - bckgDimensions[1] / 2, bckgDimensions[0], bckgDimensions[1], bckgDimensions[1] / 2);
              ctx.fill();
            }
          }}
        />
      </div>
    </div>
  );
}


// ---- Project Sidebar Component ----
function ProjectSidebar({
  projects,
  activeProject,
  onSelectProject,
  onDeleteProject,
  showNewProject,
  setShowNewProject,
  newProjectName,
  setNewProjectName,
  newProjectDesc,
  setNewProjectDesc,
  onCreateProject,
  loadingProjects,
}: {
  projects: Project[];
  activeProject: Project | null;
  onSelectProject: (p: Project) => void;
  onDeleteProject: (id: string, e: React.MouseEvent) => void;
  showNewProject: boolean;
  setShowNewProject: (v: boolean) => void;
  newProjectName: string;
  setNewProjectName: (v: string) => void;
  newProjectDesc: string;
  setNewProjectDesc: (v: string) => void;
  onCreateProject: () => void;
  loadingProjects: boolean;
}) {
  return (
    <div className="w-[260px] h-screen flex flex-col bg-[#080808] border-r border-white/5 shrink-0">
      {/* Logo */}
      <div className="p-4 border-b border-white/5 flex items-center gap-3">
        <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-emerald-500/20 to-cyan-500/20 flex items-center justify-center border border-emerald-500/25">
          <Network className="w-4 h-4 text-emerald-400" />
        </div>
        <div>
          <h2 className="text-sm font-bold text-white tracking-tight">KNOT</h2>
          <p className="text-[9px] text-gray-600 font-mono uppercase tracking-widest">Knowledge Network & Ontology Tracker</p>
        </div>
      </div>

      {/* New Project Button */}
      <div className="p-3 border-b border-white/5">
        <button
          onClick={() => setShowNewProject(!showNewProject)}
          className="w-full flex items-center justify-center gap-2 px-3 py-2.5 bg-emerald-500/10 hover:bg-emerald-500/20 border border-emerald-500/20 hover:border-emerald-500/30 text-emerald-400 rounded-lg text-xs font-medium transition-all"
        >
          <Plus className="w-3.5 h-3.5" />
          New Project
        </button>
      </div>

      {/* New Project Form */}
      <AnimatePresence>
        {showNewProject && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: 'auto', opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            className="overflow-hidden border-b border-white/5"
          >
            <div className="p-3 space-y-2">
              <input
                type="text"
                placeholder="Project name"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && onCreateProject()}
                className="w-full bg-[#141414] border border-white/10 rounded-lg px-3 py-2 text-sm focus:outline-none focus:border-emerald-500/50 placeholder:text-gray-600"
                autoFocus
              />
              <input
                type="text"
                placeholder="Description (optional)"
                value={newProjectDesc}
                onChange={(e) => setNewProjectDesc(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && onCreateProject()}
                className="w-full bg-[#141414] border border-white/10 rounded-lg px-3 py-2 text-xs focus:outline-none focus:border-emerald-500/50 placeholder:text-gray-600"
              />
              <div className="flex gap-2">
                <button
                  onClick={onCreateProject}
                  disabled={!newProjectName.trim()}
                  className="flex-1 px-3 py-1.5 bg-emerald-500 hover:bg-emerald-600 disabled:opacity-30 text-white rounded-lg text-xs font-medium transition-all"
                >
                  Create
                </button>
                <button
                  onClick={() => setShowNewProject(false)}
                  className="px-3 py-1.5 bg-white/5 hover:bg-white/10 text-gray-400 rounded-lg text-xs transition-all"
                >
                  Cancel
                </button>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Project List */}
      <div className="flex-1 overflow-y-auto">
        {loadingProjects ? (
          <div className="p-4 text-center">
            <Loader2 className="w-5 h-5 animate-spin mx-auto text-gray-500" />
          </div>
        ) : projects.length === 0 ? (
          <div className="p-4 text-center text-gray-600 text-xs">
            No projects yet
          </div>
        ) : (
          <div className="p-2 space-y-1">
            {projects.map(p => (
              <button
                key={p.id}
                onClick={() => onSelectProject(p)}
                className={cn(
                  "w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-left transition-all group",
                  activeProject?.id === p.id
                    ? 'bg-emerald-500/10 border border-emerald-500/20 text-white'
                    : 'hover:bg-white/5 text-gray-400 hover:text-gray-200 border border-transparent'
                )}
              >
                <MessageSquare className={cn(
                  "w-4 h-4 shrink-0",
                  activeProject?.id === p.id ? 'text-emerald-400' : 'text-gray-600'
                )} />
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-medium truncate">{p.name}</p>
                  {p.description && (
                    <p className="text-[10px] text-gray-600 truncate mt-0.5">{p.description}</p>
                  )}
                </div>
                <button
                  onClick={(e) => onDeleteProject(p.id, e)}
                  className="opacity-0 group-hover:opacity-100 transition-opacity p-1 rounded hover:bg-red-500/20 text-gray-500 hover:text-red-400"
                >
                  <Trash2 className="w-3 h-3" />
                </button>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="p-3 border-t border-white/5 text-[10px] text-gray-600 font-mono text-center">
        PydanticAI · SmolAgents · Groq
      </div>
    </div>
  );
}
