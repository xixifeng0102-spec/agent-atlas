import { useId } from "react";
import { BaseEdge, getBezierPath, type EdgeProps } from "@xyflow/react";

/** SVG 路径按 source → target 生成；负 dashoffset 让光点沿相同方向前进。 */
export function FlowEdge({
  id,
  sourceX,
  sourceY,
  targetX,
  targetY,
  sourcePosition,
  targetPosition,
  markerEnd,
  style,
  data,
}: EdgeProps) {
  const gradientId = useId().replace(/:/g, "");
  const recommended = data?.recommended === true;
  const [path] = getBezierPath({
    sourceX,
    sourceY,
    targetX,
    targetY,
    sourcePosition,
    targetPosition,
    curvature: 0.35,
  });
  return (
    <>
      {recommended && (
        <defs>
          <linearGradient
            id={gradientId}
            gradientUnits="userSpaceOnUse"
            x1={sourceX}
            y1={sourceY}
            x2={targetX}
            y2={targetY}
          >
            <stop offset="0%" stopColor="#ffd36a" />
            <stop offset="45%" stopColor="#ffb264" />
            <stop offset="100%" stopColor="#f477c4" />
          </linearGradient>
        </defs>
      )}
      <BaseEdge
        id={id}
        path={path}
        markerEnd={markerEnd}
        style={
          recommended ? { ...style, stroke: `url(#${gradientId})` } : style
        }
      />
      <path
        d={path}
        className="edge-stream"
        fill="none"
        stroke={style?.stroke}
        strokeWidth={2.5}
        aria-hidden="true"
      />
    </>
  );
}
