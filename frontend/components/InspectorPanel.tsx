"use client";

import { useState } from "react";
import { Loader2, Send, Sparkles, StickyNote, Trash2, Users, X } from "lucide-react";

import type {
  BoardData,
  Constellation,
  ConstellationEdge,
  Thought,
} from "@/lib/api";

interface InspectorPanelProps {
  board: BoardData;
  selectedThought: Thought | null;
  onClose: () => void;
  onFocusThought: (thought: Thought) => void;
  onDeleteThought: (id: string) => Promise<void>;
  onCreateNote: (payload: {
    content: string;
    thought_id: string;
    constellation_id: string | null;
    pos_x: number;
    pos_y: number;
    color: string;
  }) => Promise<void>;
}

const NOTE_COLORS = [
  { id: "amber", label: "Amber", swatch: "bg-amber-400" },
  { id: "sky", label: "Sky", swatch: "bg-sky-400" },
  { id: "emerald", label: "Emerald", swatch: "bg-emerald-400" },
  { id: "rose", label: "Rose", swatch: "bg-rose-400" },
];

export function InspectorPanel({
  board,
  selectedThought,
  onClose,
  onFocusThought,
  onDeleteThought,
  onCreateNote,
}: InspectorPanelProps) {
  const [noteText, setNoteText] = useState("");
  const [noteColor, setNoteColor] = useState("amber");
  const [savingNote, setSavingNote] = useState(false);
  const [deleting, setDeleting] = useState(false);

  if (!selectedThought) return null;

  const constellation: Constellation | undefined = board.constellations.find(
    (c) => c.id === selectedThought.constellation_id
  );

  const thoughtMap = new Map(board.thoughts.map((t) => [t.id, t]));

  const relatedEdges: Array<{ edge: ConstellationEdge; other: Thought }> = [];
  for (const edge of board.edges) {
    if (edge.source_thought_id === selectedThought.id) {
      const other = thoughtMap.get(edge.target_thought_id);
      if (other) relatedEdges.push({ edge, other });
    } else if (edge.target_thought_id === selectedThought.id) {
      const other = thoughtMap.get(edge.source_thought_id);
      if (other) relatedEdges.push({ edge, other });
    }
  }

  const goldilocksMatches = relatedEdges
    .filter((r) => r.edge.band === "goldilocks")
    .sort((a, b) => b.edge.weight - a.edge.weight);

  const tooCloseEchoes = relatedEdges
    .filter((r) => r.edge.band === "too_close")
    .sort((a, b) => b.edge.similarity - a.edge.similarity);

  const attachedNotes = board.notes.filter(
    (n) =>
      n.thought_id === selectedThought.id ||
      (selectedThought.constellation_id &&
        n.constellation_id === selectedThought.constellation_id)
  );

  async function handlePostNote(e: React.FormEvent) {
    e.preventDefault();
    if (!selectedThought || !noteText.trim()) return;
    setSavingNote(true);
    try {
      await onCreateNote({
        content: noteText,
        thought_id: selectedThought.id,
        constellation_id: selectedThought.constellation_id,
        pos_x: selectedThought.pos_x + 280,
        pos_y: selectedThought.pos_y + (attachedNotes.length % 3) * 110,
        color: noteColor,
      });
      setNoteText("");
    } finally {
      setSavingNote(false);
    }
  }

  async function handleDelete() {
    if (!selectedThought) return;
    setDeleting(true);
    try {
      await onDeleteThought(selectedThought.id);
      onClose();
    } finally {
      setDeleting(false);
    }
  }

  return (
    <aside className="flex h-full w-full max-w-[390px] flex-col border-l border-slate-800 bg-[#0b1120] text-slate-100 shadow-[-16px_0_40px_rgba(0,0,0,0.45)]">
      <div className="flex items-start justify-between gap-3 border-b border-slate-800/80 px-5 py-4">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-full"
              style={{ backgroundColor: constellation?.color || "#64748b" }}
            />
            <span className="truncate text-xs font-medium text-slate-300">
              {constellation ? constellation.name : "Unmapped star"}
            </span>
          </div>
          <h2 className="mt-1.5 text-base font-semibold leading-snug text-slate-100">
            {selectedThought.title}
          </h2>
          <p className="mt-0.5 text-xs text-slate-400">
            By {selectedThought.is_mine ? "You" : selectedThought.author_name}
          </p>
        </div>

        <button
          type="button"
          onClick={onClose}
          aria-label="Close inspector"
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-200"
        >
          <X className="h-4 w-4" strokeWidth={2} />
        </button>
      </div>

      <div className="flex-1 space-y-6 overflow-y-auto px-5 py-4">
        <section>
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-300">
            {selectedThought.description}
          </p>
        </section>

        <section>
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <Sparkles className="h-3.5 w-3.5 text-sky-400" strokeWidth={2} />
              Goldilocks Helper Matches
            </h3>
            <span className="font-mono text-[11px] text-slate-400">
              {Math.round(board.thresholds.min_sim * 100)}–
              {Math.round(board.thresholds.max_sim * 100)}%
            </span>
          </div>

          {goldilocksMatches.length === 0 ? (
            <p className="mt-2 rounded-lg border border-slate-800 bg-[#070b14] p-3 text-xs leading-relaxed text-slate-400">
              No complementary thoughts in the helper zone yet. As more people add related thoughts, matches will appear here.
            </p>
          ) : (
            <ul className="mt-2.5 space-y-2">
              {goldilocksMatches.map(({ edge, other }) => (
                <li key={edge.id}>
                  <button
                    type="button"
                    onClick={() => onFocusThought(other)}
                    className="w-full rounded-xl border border-slate-800 bg-[#0e1525] p-3 text-left transition-colors hover:border-sky-500/50 hover:bg-[#131c31]"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs font-medium text-slate-400">
                        {other.is_mine ? "Your other thought" : other.author_name}
                      </span>
                      <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 font-mono text-[11px] text-sky-300">
                        {Math.round(edge.similarity * 100)}%
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-sm font-medium text-slate-100">
                      {other.title}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>

        {tooCloseEchoes.length > 0 && (
          <section>
            <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-rose-300/90">
              <Users className="h-3.5 w-3.5" strokeWidth={2} />
              Too Close (Excluded from grouping)
            </h3>
            <ul className="mt-2 space-y-2">
              {tooCloseEchoes.map(({ edge, other }) => (
                <li key={edge.id}>
                  <button
                    type="button"
                    onClick={() => onFocusThought(other)}
                    className="w-full rounded-xl border border-rose-500/25 bg-rose-950/20 p-3 text-left transition-colors hover:border-rose-400/50"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate text-xs text-slate-400">
                        {other.is_mine ? "You" : other.author_name}
                      </span>
                      <span className="font-mono text-[11px] text-rose-300">
                        {Math.round(edge.similarity * 100)}% echo
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-1 text-sm text-slate-200">{other.title}</p>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section>
          <h3 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
            <StickyNote className="h-3.5 w-3.5 text-amber-400" strokeWidth={2} />
            Leave a whiteboard help note
          </h3>

          <form onSubmit={handlePostNote} className="mt-2.5 space-y-2.5">
            <textarea
              rows={3}
              required
              maxLength={1000}
              value={noteText}
              onChange={(e) => setNoteText(e.target.value)}
              placeholder="Offer a suggestion, resource, or angle that could help..."
              className="w-full rounded-lg border border-slate-700/80 bg-[#070b14] px-3 py-2 text-xs leading-relaxed text-slate-100 placeholder:text-slate-500 focus:border-amber-400 focus:outline-none"
            />
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-1.5">
                {NOTE_COLORS.map((c) => (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => setNoteColor(c.id)}
                    aria-label={`${c.label} note color`}
                    className={`h-5 w-5 rounded-full ${c.swatch} transition-transform ${
                      noteColor === c.id ? "ring-2 ring-white ring-offset-2 ring-offset-[#0b1120]" : "opacity-65 hover:opacity-100"
                    }`}
                  />
                ))}
              </div>
              <button
                type="submit"
                disabled={savingNote || !noteText.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-amber-400 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-300 disabled:opacity-50"
              >
                {savingNote ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Send className="h-3.5 w-3.5" />
                )}
                Pin note
              </button>
            </div>
          </form>
        </section>
      </div>

      {selectedThought.is_mine && (
        <div className="border-t border-slate-800/80 px-5 py-3">
          <button
            type="button"
            onClick={handleDelete}
            disabled={deleting}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-rose-500/40 bg-rose-950/30 px-3 py-2 text-xs font-medium text-rose-200 transition-colors hover:bg-rose-950/60 disabled:opacity-50"
          >
            {deleting ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Trash2 className="h-3.5 w-3.5" />
            )}
            Delete my thought
          </button>
        </div>
      )}
    </aside>
  );
}
