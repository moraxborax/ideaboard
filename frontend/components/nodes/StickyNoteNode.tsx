"use client";

import { memo } from "react";
import { type Node, type NodeProps } from "@xyflow/react";
import { StickyNote, Trash2 } from "lucide-react";

export interface StickyNoteNodeData extends Record<string, unknown> {
  id: string;
  content: string;
  authorName: string;
  isMine: boolean;
  color: string;
  onDelete?: (id: string) => void;
}

export type StickyNoteNodeType = Node<StickyNoteNodeData, "stickyNote">;

const NOTE_STYLES: Record<string, string> = {
  amber: "border-amber-400/40 bg-amber-950/75 text-amber-100",
  sky: "border-sky-400/40 bg-sky-950/75 text-sky-100",
  emerald: "border-emerald-400/40 bg-emerald-950/75 text-emerald-100",
  rose: "border-rose-400/40 bg-rose-950/75 text-rose-100",
};

function StickyNoteNodeComponent({ data }: NodeProps<StickyNoteNodeType>) {
  const style = NOTE_STYLES[data.color] || NOTE_STYLES.amber;

  return (
    <div
      className={`w-[210px] rounded-xl border p-3 shadow-[0_10px_24px_rgba(0,0,0,0.45)] ${style}`}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-[11px] font-medium opacity-85">
          <StickyNote className="h-3.5 w-3.5" strokeWidth={1.75} />
          <span className="truncate">{data.isMine ? "You" : data.authorName}</span>
        </div>
        {data.isMine && data.onDelete && (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              data.onDelete?.(data.id);
            }}
            aria-label="Delete note"
            className="rounded p-1 opacity-70 transition-opacity hover:opacity-100"
          >
            <Trash2 className="h-3.5 w-3.5" strokeWidth={1.75} />
          </button>
        )}
      </div>
      <p className="mt-2 whitespace-pre-wrap text-xs leading-relaxed">{data.content}</p>
    </div>
  );
}

export const StickyNoteNode = memo(StickyNoteNodeComponent);
