"use client";

import { memo } from "react";
import { type Node, type NodeProps } from "@xyflow/react";

export interface ConstellationHaloData extends Record<string, unknown> {
  name: string;
  color: string;
  avgSimilarity: number;
  width: number;
  height: number;
}

export type ConstellationHaloNodeType = Node<ConstellationHaloData, "constellationHalo">;

function ConstellationHaloComponent({ data }: NodeProps<ConstellationHaloNodeType>) {
  return (
    <div
      className="pointer-events-none relative rounded-3xl border border-dashed"
      style={{
        width: data.width,
        height: data.height,
        borderColor: `${data.color}55`,
        background: `radial-gradient(circle at 50% 50%, ${data.color}16 0%, ${data.color}06 65%, transparent 100%)`,
      }}
    >
      <div
        className="absolute -top-3.5 left-5 inline-flex items-center gap-2 rounded-full border bg-[#070b14] px-3 py-1 text-xs font-medium text-slate-200 shadow-sm"
        style={{ borderColor: `${data.color}66` }}
      >
        <span
          className="h-2 w-2 rounded-full"
          style={{ backgroundColor: data.color }}
        />
        <span>{data.name}</span>
        {data.avgSimilarity > 0 && (
          <span className="font-mono text-[11px] text-slate-400">
            {Math.round(data.avgSimilarity * 100)}%
          </span>
        )}
      </div>
    </div>
  );
}

export const ConstellationHaloNode = memo(ConstellationHaloComponent);
