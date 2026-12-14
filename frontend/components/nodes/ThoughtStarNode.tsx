"use client";

import { memo } from "react";
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { Lock, Move, Sparkles } from "lucide-react";

export interface ThoughtNodeData extends Record<string, unknown> {
  id: string;
  title: string;
  description: string;
  authorName: string;
  isMine: boolean;
  constellationName: string | null;
  constellationColor: string;
  isSelected: boolean;
}

export type ThoughtNodeType = Node<ThoughtNodeData, "thoughtStar">;

function ThoughtStarNodeComponent({ data }: NodeProps<ThoughtNodeType>) {
  const accent = data.constellationColor || "#38bdf8";

  return (
    <div
      className={`group relative w-[248px] rounded-xl border bg-[#0e1525]/95 p-3.5 text-left transition-shadow ${
        data.isSelected
          ? "border-sky-400 shadow-[0_12px_32px_rgba(56,189,248,0.22)]"
          : "border-slate-700/80 shadow-[0_10px_28px_rgba(0,0,0,0.5)] hover:border-slate-500"
      }`}
    >
      <Handle
        type="target"
        position={Position.Top}
        className="!h-2 !w-2 !border-0 !bg-transparent !opacity-0"
      />
      <Handle
        type="source"
        position={Position.Bottom}
        className="!h-2 !w-2 !border-0 !bg-transparent !opacity-0"
      />

      <div className="flex items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2">
          <span
            className="h-2.5 w-2.5 shrink-0 rounded-full"
            style={{ backgroundColor: accent }}
          />
          <span className="truncate text-[11px] font-medium text-slate-300">
            {data.constellationName ?? "Unmapped star"}
          </span>
        </div>

        <span
          className="inline-flex shrink-0 items-center gap-1 rounded-full border border-slate-700/80 bg-[#070b14] px-2 py-0.5 text-[10px] font-medium text-slate-300"
          title={data.isMine ? "Your thought (drag to move)" : `Posted by ${data.authorName}`}
        >
          {data.isMine ? (
            <>
              <Move className="h-2.5 w-2.5 text-sky-400" strokeWidth={2} />
              You
            </>
          ) : (
            <>
              <Lock className="h-2.5 w-2.5 text-slate-500" strokeWidth={2} />
              {data.authorName}
            </>
          )}
        </span>
      </div>

      <h3 className="mt-2 line-clamp-2 text-sm font-semibold leading-snug text-slate-100">
        {data.title}
      </h3>

      <p className="mt-1.5 line-clamp-3 text-xs leading-relaxed text-slate-400">
        {data.description}
      </p>

      {data.constellationName && (
        <div className="mt-2.5 flex items-center gap-1 text-[11px] text-slate-400">
          <Sparkles className="h-3 w-3 shrink-0" style={{ color: accent }} strokeWidth={1.75} />
          <span>Click to inspect matches</span>
        </div>
      )}
    </div>
  );
}

export const ThoughtStarNode = memo(ThoughtStarNodeComponent);
