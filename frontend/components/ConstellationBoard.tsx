"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type OnNodeDrag,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Compass,
  Eye,
  EyeOff,
  Loader2,
  LogOut,
  Plus,
  Sparkles,
  StickyNote,
} from "lucide-react";

import { authApi, boardApi, type BoardData, type Thought, type User } from "@/lib/api";
import {
  ThoughtStarNode,
  type ThoughtNodeType,
} from "@/components/nodes/ThoughtStarNode";
import {
  StickyNoteNode,
  type StickyNoteNodeType,
} from "@/components/nodes/StickyNoteNode";
import {
  ConstellationHaloNode,
  type ConstellationHaloNodeType,
} from "@/components/nodes/ConstellationHaloNode";
import {
  GoldilocksEdge,
  type GoldilocksEdgeType,
} from "@/components/edges/GoldilocksEdge";
import { ThoughtComposerModal } from "@/components/ThoughtComposerModal";
import { InspectorPanel } from "@/components/InspectorPanel";

const nodeTypes = {
  thoughtStar: ThoughtStarNode,
  stickyNote: StickyNoteNode,
  constellationHalo: ConstellationHaloNode,
};

const edgeTypes = {
  goldilocks: GoldilocksEdge,
};

type AppNode = ThoughtNodeType | StickyNoteNodeType | ConstellationHaloNodeType;

function WhiteboardCanvas() {
  const router = useRouter();
  const { fitView, setCenter } = useReactFlow();

  const [user, setUser] = useState<User | null>(null);
  const [board, setBoard] = useState<BoardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedThoughtId, setSelectedThoughtId] = useState<string | null>(null);
  const [composerOpen, setComposerOpen] = useState(false);
  const [filterMode, setFilterMode] = useState<"all" | "mine">("all");
  const [showEchoEdges, setShowEchoEdges] = useState(false);
  const [showNotes, setShowNotes] = useState(true);

  const loadData = useCallback(async () => {
    try {
      const [me, boardData] = await Promise.all([authApi.me(), boardApi.getBoard()]);
      setUser(me);
      setBoard(boardData);
      setError(null);
    } catch {
      router.push("/login");
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleDeleteNote = useCallback(
    async (noteId: string) => {
      await boardApi.deleteNote(noteId);
      setBoard((prev) =>
        prev ? { ...prev, notes: prev.notes.filter((n) => n.id !== noteId) } : prev
      );
    },
    []
  );

  const constellationMap = useMemo(() => {
    const map = new Map<string, BoardData["constellations"][number]>();
    if (board) {
      for (const c of board.constellations) {
        map.set(c.id, c);
      }
    }
    return map;
  }, [board]);

  const myConstellationIds = useMemo(() => {
    const ids = new Set<string>();
    if (board) {
      for (const t of board.thoughts) {
        if (t.is_mine && t.constellation_id) {
          ids.add(t.constellation_id);
        }
      }
    }
    return ids;
  }, [board]);

  const visibleThoughts = useMemo(() => {
    if (!board) return [];
    if (filterMode === "all") return board.thoughts;
    return board.thoughts.filter(
      (t) =>
        t.is_mine ||
        (t.constellation_id !== null && myConstellationIds.has(t.constellation_id))
    );
  }, [board, filterMode, myConstellationIds]);

  const visibleThoughtIds = useMemo(
    () => new Set(visibleThoughts.map((t) => t.id)),
    [visibleThoughts]
  );

  const computedNodes = useMemo(() => {
    if (!board) return [];
    const result: AppNode[] = [];

    // 1. Constellation halos behind cards
    const grouped = new Map<string, Thought[]>();
    for (const t of visibleThoughts) {
      if (t.constellation_id) {
        const list = grouped.get(t.constellation_id) || [];
        list.push(t);
        grouped.set(t.constellation_id, list);
      }
    }

    for (const [cid, members] of grouped.entries()) {
      const c = constellationMap.get(cid);
      if (!c || members.length < 2) continue;
      const xs = members.map((m) => m.pos_x);
      const ys = members.map((m) => m.pos_y);
      const padX = 56;
      const padTop = 52;
      const padBottom = 56;
      const cardW = 248;
      const cardH = 160;
      const minX = Math.min(...xs) - padX;
      const minY = Math.min(...ys) - padTop;
      const maxX = Math.max(...xs) + cardW + padX;
      const maxY = Math.max(...ys) + cardH + padBottom;

      result.push({
        id: `halo-${cid}`,
        type: "constellationHalo",
        position: { x: minX, y: minY },
        draggable: false,
        selectable: false,
        zIndex: -1,
        data: {
          name: c.name,
          color: c.color,
          avgSimilarity: c.avg_similarity,
          width: maxX - minX,
          height: maxY - minY,
        },
      });
    }

    // 2. Thought Star-Cards
    for (const t of visibleThoughts) {
      const c = t.constellation_id ? constellationMap.get(t.constellation_id) : undefined;
      result.push({
        id: t.id,
        type: "thoughtStar",
        position: { x: t.pos_x, y: t.pos_y },
        draggable: t.is_mine,
        zIndex: 10,
        data: {
          id: t.id,
          title: t.title,
          description: t.description,
          authorName: t.author_name,
          isMine: t.is_mine,
          constellationName: c?.name ?? null,
          constellationColor: c?.color ?? "#64748b",
          isSelected: selectedThoughtId === t.id,
        },
      });
    }

    // 3. Collaborative sticky notes
    if (showNotes) {
      for (const n of board.notes) {
        if (
          filterMode === "mine" &&
          !n.is_mine &&
          n.thought_id &&
          !visibleThoughtIds.has(n.thought_id)
        ) {
          continue;
        }
        result.push({
          id: `note-${n.id}`,
          type: "stickyNote",
          position: { x: n.pos_x, y: n.pos_y },
          draggable: n.is_mine,
          zIndex: 15,
          data: {
            id: n.id,
            content: n.content,
            authorName: n.author_name,
            isMine: n.is_mine,
            color: n.color,
            onDelete: n.is_mine ? handleDeleteNote : undefined,
          },
        });
      }
    }

    return result;
  }, [
    board,
    constellationMap,
    filterMode,
    handleDeleteNote,
    selectedThoughtId,
    showNotes,
    visibleThoughtIds,
    visibleThoughts,
  ]);

  const computedEdges = useMemo<GoldilocksEdgeType[]>(() => {
    if (!board) return [];
    const list: GoldilocksEdgeType[] = [];
    const thoughtMap = new Map(board.thoughts.map((t) => [t.id, t]));

    for (const e of board.edges) {
      if (!visibleThoughtIds.has(e.source_thought_id) || !visibleThoughtIds.has(e.target_thought_id)) {
        continue;
      }
      if (e.band === "too_close" && !showEchoEdges) {
        continue;
      }
      const src = thoughtMap.get(e.source_thought_id);
      const cid = src?.constellation_id;
      const color = cid ? constellationMap.get(cid)?.color || "#38bdf8" : "#38bdf8";

      list.push({
        id: e.id,
        source: e.source_thought_id,
        target: e.target_thought_id,
        type: "goldilocks",
        data: {
          similarity: e.similarity,
          band: e.band,
          weight: e.weight,
          color,
        },
      });
    }
    return list;
  }, [board, constellationMap, showEchoEdges, visibleThoughtIds]);

  const [nodes, setNodes, onNodesChange] = useNodesState<AppNode>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<GoldilocksEdgeType>([]);

  useEffect(() => {
    setNodes(computedNodes);
  }, [computedNodes, setNodes]);

  useEffect(() => {
    setEdges(computedEdges);
  }, [computedEdges, setEdges]);

  const selectedThought = useMemo(
    () => board?.thoughts.find((t) => t.id === selectedThoughtId) ?? null,
    [board, selectedThoughtId]
  );

  async function handleCreateThought(payload: { title: string; description: string }) {
    const created = await boardApi.createThought(payload);
    const updatedBoard = await boardApi.getBoard();
    setBoard(updatedBoard);
    setSelectedThoughtId(created.id);
    const placed = updatedBoard.thoughts.find((t) => t.id === created.id);
    if (placed) {
      setTimeout(() => {
        setCenter(placed.pos_x + 124, placed.pos_y + 80, { zoom: 1, duration: 500 });
      }, 60);
    }
  }

  async function handleDeleteThought(id: string) {
    await boardApi.deleteThought(id);
    const updatedBoard = await boardApi.getBoard();
    setBoard(updatedBoard);
  }

  async function handleCreateNote(payload: {
    content: string;
    thought_id: string;
    constellation_id: string | null;
    pos_x: number;
    pos_y: number;
    color: string;
  }) {
    const created = await boardApi.createNote(payload);
    setBoard((prev) => (prev ? { ...prev, notes: [...prev.notes, created] } : prev));
  }

  const handleNodeDragStop: OnNodeDrag = async (_event, node) => {
    if (node.type === "thoughtStar") {
      setBoard((prev) =>
        prev
          ? {
              ...prev,
              thoughts: prev.thoughts.map((t) =>
                t.id === node.id
                  ? { ...t, pos_x: node.position.x, pos_y: node.position.y, is_custom_pos: true }
                  : t
              ),
            }
          : prev
      );
      await boardApi.updateThought(node.id, {
        pos_x: node.position.x,
        pos_y: node.position.y,
      });
    } else if (node.type === "stickyNote") {
      const noteId = node.id.replace("note-", "");
      setBoard((prev) =>
        prev
          ? {
              ...prev,
              notes: prev.notes.map((n) =>
                n.id === noteId ? { ...n, pos_x: node.position.x, pos_y: node.position.y } : n
              ),
            }
          : prev
      );
      await boardApi.updateNote(noteId, {
        pos_x: node.position.x,
        pos_y: node.position.y,
      });
    }
  };

  async function handleLogout() {
    await authApi.logout();
    router.push("/login");
    router.refresh();
  }

  function focusMyStars() {
    if (!board) return;
    const mine = board.thoughts.filter((t) => t.is_mine);
    if (mine.length === 0) return;
    fitView({
      nodes: mine.map((t) => ({ id: t.id })),
      padding: 0.35,
      duration: 500,
    });
  }

  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-[#070b14] text-slate-300">
        <div className="flex items-center gap-2.5 text-sm">
          <Loader2 className="h-4 w-4 animate-spin text-sky-400" />
          Loading constellation whiteboard...
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-[#070b14] text-slate-100">
      {/* Top Toolbar */}
      <header className="z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/90 bg-[#0b1120]/95 px-4 py-2.5 backdrop-blur-xs">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-sky-400/30 bg-sky-500/10 text-sky-400">
              <Sparkles className="h-4 w-4" strokeWidth={1.75} />
            </span>
            <span className="text-base font-semibold tracking-tight">Ideaboard</span>
          </div>

          <div className="hidden h-5 w-px bg-slate-800 sm:block" />

          <div className="flex items-center rounded-lg border border-slate-800 bg-[#070b14] p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setFilterMode("all")}
              className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                filterMode === "all"
                  ? "bg-slate-800 text-slate-100"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              All stars
            </button>
            <button
              type="button"
              onClick={() => setFilterMode("mine")}
              className={`rounded-md px-2.5 py-1 font-medium transition-colors ${
                filterMode === "mine"
                  ? "bg-slate-800 text-slate-100"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              My constellations
            </button>
          </div>

          <button
            type="button"
            onClick={() => setShowEchoEdges((v) => !v)}
            className={`hidden items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors md:inline-flex ${
              showEchoEdges
                ? "border-rose-500/40 bg-rose-950/30 text-rose-200"
                : "border-slate-800 bg-[#070b14] text-slate-400 hover:text-slate-200"
            }`}
          >
            {showEchoEdges ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
            Echoes
          </button>

          <button
            type="button"
            onClick={() => setShowNotes((v) => !v)}
            className={`hidden items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors md:inline-flex ${
              showNotes
                ? "border-amber-500/40 bg-amber-950/30 text-amber-200"
                : "border-slate-800 bg-[#070b14] text-slate-400 hover:text-slate-200"
            }`}
          >
            <StickyNote className="h-3.5 w-3.5" />
            Notes
          </button>
        </div>

        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={focusMyStars}
            className="hidden items-center gap-1.5 rounded-lg border border-slate-700/80 bg-[#070b14] px-3 py-1.5 text-xs font-medium text-slate-300 hover:border-slate-600 hover:text-slate-100 sm:inline-flex"
          >
            <Compass className="h-3.5 w-3.5 text-sky-400" />
            Focus mine
          </button>

          <button
            type="button"
            onClick={() => setComposerOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-sky-500 px-3.5 py-1.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-sky-400"
          >
            <Plus className="h-3.5 w-3.5" strokeWidth={2.25} />
            Add thought
          </button>

          <div className="hidden h-5 w-px bg-slate-800 sm:block" />

          {user && (
            <div className="hidden items-center gap-2 lg:flex">
              {user.avatar_url ? (
                <img
                  src={user.avatar_url}
                  alt={user.display_name}
                  className="h-6 w-6 rounded-full border border-slate-700 object-cover"
                />
              ) : (
                <span className="flex h-6 w-6 items-center justify-center rounded-full border border-slate-700 bg-slate-800 text-[11px] font-semibold text-slate-200">
                  {user.display_name.slice(0, 1).toUpperCase()}
                </span>
              )}
              <span className="text-xs text-slate-300">@{user.github_login}</span>
            </div>
          )}

          <a
            href="https://github.com/moraxborax/ideaboard"
            target="_blank"
            rel="noopener noreferrer"
            aria-label="View Ideaboard on GitHub"
            title="GitHub repository"
            className="inline-flex items-center justify-center rounded-lg border border-slate-800 bg-[#070b14] p-1.5 text-slate-400 transition-colors hover:border-slate-700 hover:text-slate-100"
          >
            <svg aria-hidden="true" viewBox="0 0 24 24" className="h-4 w-4 fill-current">
              <path d="M12 0C5.37 0 0 5.37 0 12c0 5.31 3.435 9.795 8.205 11.385.6.105.825-.255.825-.57 0-.285-.015-1.23-.015-2.235-3.015.555-3.795-.735-4.035-1.41-.135-.345-.72-1.41-1.23-1.695-.42-.225-1.02-.78-.015-.795.945-.015 1.62.87 1.845 1.23 1.08 1.815 2.805 1.305 3.495.99.105-.78.42-1.305.765-1.605-2.67-.3-5.46-1.335-5.46-5.925 0-1.305.465-2.385 1.23-3.225-.12-.3-.54-1.53.12-3.18 0 0 1.005-.315 3.3 1.23.96-.27 1.98-.405 3-.405s2.04.135 3 .405c2.295-1.56 3.3-1.23 3.3-1.23.66 1.65.24 2.88.12 3.18.765.84 1.23 1.905 1.23 3.225 0 4.605-2.805 5.625-5.475 5.925.435.375.81 1.095.81 2.22 0 1.605-.015 2.895-.015 3.3 0 .315.225.69.825.57A12.02 12.02 0 0 0 24 12c0-6.63-5.37-12-12-12Z" />
            </svg>
          </a>

          <button
            type="button"
            onClick={handleLogout}
            aria-label="Sign out"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-[#070b14] px-2.5 py-1.5 text-xs font-medium text-slate-400 hover:text-slate-200"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Sign out</span>
          </button>
        </div>
      </header>

      {error && (
        <div className="border-b border-rose-500/40 bg-rose-950/50 px-4 py-2 text-xs text-rose-200">
          {error}
        </div>
      )}

      {/* Main Canvas + Inspector */}
      <div className="relative flex flex-1 overflow-hidden">
        <div className="relative flex-1">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            nodeTypes={nodeTypes}
            edgeTypes={edgeTypes}
            onNodeClick={(_e, node) => {
              if (node.type === "thoughtStar") {
                setSelectedThoughtId(node.id);
              }
            }}
            onPaneClick={() => setSelectedThoughtId(null)}
            onNodeDragStop={handleNodeDragStop}
            fitView
            fitViewOptions={{ padding: 0.3 }}
            minZoom={0.2}
            maxZoom={2.2}
          >
            <Background
              variant={BackgroundVariant.Dots}
              gap={28}
              size={1.25}
              color="rgba(148, 163, 184, 0.22)"
            />
            <Controls showInteractive={false} />
            <MiniMap
              pannable
              zoomable
              nodeColor={(n) => {
                if (n.type === "stickyNote") return "#fbbf24";
                if (n.type === "thoughtStar") {
                  return (n.data as ThoughtNodeType["data"]).constellationColor || "#38bdf8";
                }
                return "transparent";
              }}
            />
          </ReactFlow>

          {board && board.thoughts.length === 0 && (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center p-6">
              <div className="pointer-events-auto max-w-md rounded-2xl border border-slate-800 bg-[#0e1525]/95 p-7 text-center shadow-[0_24px_60px_rgba(0,0,0,0.6)]">
                <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-xl border border-sky-400/30 bg-sky-500/10 text-sky-400">
                  <Sparkles className="h-5 w-5" strokeWidth={1.75} />
                </div>
                <h2 className="mt-4 text-lg font-semibold text-slate-100">
                  The sky is clear
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-400">
                  Add your first thought to place a star on the whiteboard. As others share thoughts, Ideaboard connects ideas that are close enough to help without being identical.
                </p>
                <button
                  type="button"
                  onClick={() => setComposerOpen(true)}
                  className="mt-5 inline-flex items-center gap-2 rounded-lg bg-sky-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-sky-400"
                >
                  <Plus className="h-4 w-4" strokeWidth={2.25} />
                  Add the first thought
                </button>
              </div>
            </div>
          )}
        </div>

        {board && selectedThought && (
          <InspectorPanel
            board={board}
            selectedThought={selectedThought}
            onClose={() => setSelectedThoughtId(null)}
            onFocusThought={(thought) => {
              setSelectedThoughtId(thought.id);
              setCenter(thought.pos_x + 124, thought.pos_y + 80, {
                zoom: 1,
                duration: 450,
              });
            }}
            onDeleteThought={handleDeleteThought}
            onCreateNote={handleCreateNote}
          />
        )}
      </div>

      <ThoughtComposerModal
        open={composerOpen}
        onClose={() => setComposerOpen(false)}
        onSubmit={handleCreateThought}
      />
    </div>
  );
}

export function ConstellationBoard() {
  return (
    <ReactFlowProvider>
      <WhiteboardCanvas />
    </ReactFlowProvider>
  );
}
