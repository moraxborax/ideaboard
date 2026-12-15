"use client";

import { useState } from "react";
import {
  BaseEdge,
  EdgeLabelRenderer,
  getStraightPath,
  useInternalNode,
  type Edge,
  type EdgeProps,
} from "@xyflow/react";

export interface GoldilocksEdgeData extends Record<string, unknown> {
  similarity: number;
  band: "goldilocks" | "too_close";
  weight: number;
  color: string;
}

export type GoldilocksEdgeType = Edge<GoldilocksEdgeData, "goldilocks">;

export function GoldilocksEdge({
  id,
  source,
  target,
  sourceX,
  sourceY,
  targetX,
  targetY,
  data,
  selected,
}: EdgeProps<GoldilocksEdgeType>) {
  const [hovered, setHovered] = useState(false);
  const sourceNode = useInternalNode(source);
  const targetNode = useInternalNode(target);

  const sx =
    sourceNode?.measured.width != null
      ? sourceNode.internals.positionAbsolute.x + sourceNode.measured.width / 2
      : sourceX;
  const sy =
    sourceNode?.measured.height != null
      ? sourceNode.internals.positionAbsolute.y + sourceNode.measured.height / 2
      : sourceY;
  const tx =
    targetNode?.measured.width != null
      ? targetNode.internals.positionAbsolute.x + targetNode.measured.width / 2
      : targetX;
  const ty =
    targetNode?.measured.height != null
      ? targetNode.internals.positionAbsolute.y + targetNode.measured.height / 2
      : targetY;

  const [edgePath, labelX, labelY] = getStraightPath({
    sourceX: sx,
    sourceY: sy,
    targetX: tx,
    targetY: ty,
  });

  const isTooClose = data?.band === "too_close";
  const weight = data?.weight ?? 0.6;
  const simPct = Math.round((data?.similarity ?? 0) * 100);
  const strokeColor = isTooClose ? "#fb7185" : data?.color || "#38bdf8";

  return (
    <>
      <BaseEdge
        id={id}
        path={edgePath}
        interactionWidth={18}
        style={{
          stroke: strokeColor,
          strokeWidth: isTooClose ? 1.5 : 1.5 + weight * 2.2,
          strokeOpacity: isTooClose ? 0.45 : hovered || selected ? 0.95 : 0.35 + weight * 0.45,
          strokeDasharray: isTooClose ? "6 6" : undefined,
        }}
      />
      <path
        d={edgePath}
        fill="none"
        stroke="transparent"
        strokeWidth={20}
        onMouseEnter={() => setHovered(true)}
        onMouseLeave={() => setHovered(false)}
      />
      {(hovered || selected) && (
        <EdgeLabelRenderer>
          <div
            style={{
              transform: `translate(-50%, -50%) translate(${labelX}px, ${labelY}px)`,
            }}
            className="nodrag nopan pointer-events-none absolute z-50 rounded-full border border-slate-700 bg-[#070b14]/95 px-2.5 py-1 font-mono text-[11px] font-medium text-slate-200 shadow-lg"
          >
            {simPct}% · {isTooClose ? "Too close (echo)" : "Goldilocks match"}
          </div>
        </EdgeLabelRenderer>
      )}
    </>
  );
}
