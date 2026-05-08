import {
  Background,
  BackgroundVariant,
  Controls,
  Handle,
  MarkerType,
  Panel,
  Position,
  ReactFlow,
  ReactFlowProvider,
  useReactFlow,
  type Edge,
  type Node,
  type NodeProps,
  type Viewport,
} from "@xyflow/react";
import { memo, useCallback, useEffect, useMemo, useRef } from "react";

import type { ActiveAiDraftAction, AiDraftExploreBy, TreeNode } from "../types";
import { EmptyBox, LoadingButtonContent } from "./common";

const NODE_X_GAP = 248;
const NODE_VERTICAL_GAP = 28;
const NODE_BASE_HEIGHT = 78;
const NODE_SELECTED_HEIGHT = 286;
const ROOT_NODE_WIDTH = 228;
const CHILD_NODE_WIDTH = 196;

type CanvasNodeData = Record<string, unknown> & {
  title: string;
  kind: string;
  childCount: number;
  isRoot: boolean;
  isCollapsed: boolean;
  addChildTitle: string;
  addChildPlaceholder: string;
  draftAddChildLabel: string;
  draftAiExpandLabel: string;
  draftAiExploreQuestionLabel: string;
  draftAiExploreRiskLabel: string;
  draftAiExploreActionLabel: string;
  draftAiExploreEvidenceLabel: string;
  collapseNodeLabel: string;
  expandNodeLabel: string;
  activeAiDraftAction: ActiveAiDraftAction | null;
  canDraftAddChild: boolean;
  onAddChildTitleChange: (value: string) => void;
  onToggleCollapse: () => void;
  onDraftAddChild: () => void;
  onDraftAiExpand: () => void;
  onDraftAiExplore: (by: AiDraftExploreBy) => void;
};

type CanvasFlowNode = Node<CanvasNodeData, "mindmap">;

const nodeTypes = {
  mindmap: memo(function MindMapNode({
    data,
    selected,
  }: NodeProps<CanvasFlowNode>) {
    const hasActiveAiDraft = Boolean(data.activeAiDraftAction);

    return (
      <div
        className="nodex-flow__node-card"
        data-selected={selected ? "true" : "false"}
        data-root={data.isRoot ? "true" : "false"}
      >
        <Handle
          className="nodex-flow__handle"
          isConnectable={false}
          position={Position.Left}
          type="target"
        />
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="nodex-flow__node-title">{data.title}</div>
            <div className="nodex-flow__node-kind">{data.kind}</div>
          </div>
          <div className="flex items-center gap-2">
            {data.childCount ? (
              <button
                className="nodex-flow__node-icon-button"
                onClick={(event) => {
                  event.stopPropagation();
                  data.onToggleCollapse();
                }}
                aria-label={data.isCollapsed ? data.expandNodeLabel : data.collapseNodeLabel}
                title={data.isCollapsed ? data.expandNodeLabel : data.collapseNodeLabel}
                type="button"
              >
                {data.isCollapsed ? <ChevronRightIcon /> : <ChevronDownIcon />}
              </button>
            ) : null}
            {data.childCount ? (
              <div className="nodex-flow__node-pill">{data.childCount}</div>
            ) : null}
          </div>
        </div>
        {selected ? (
          <div
            className="nodex-flow__node-actions"
            onClick={(event) => event.stopPropagation()}
            onMouseDown={(event) => event.stopPropagation()}
          >
            <input
              className="nodex-flow__node-input"
              placeholder={data.addChildPlaceholder}
              value={data.addChildTitle}
              onChange={(event) => data.onAddChildTitleChange(event.target.value)}
            />
            <div className="nodex-flow__node-action-row">
              <button
                className="nodex-flow__node-action nodex-flow__node-action--ghost"
                disabled={hasActiveAiDraft}
                onClick={() => data.onDraftAiExpand()}
                type="button"
              >
                <LoadingButtonContent
                  loading={isActiveAiExpandAction(data.activeAiDraftAction)}
                >
                  {data.draftAiExpandLabel}
                </LoadingButtonContent>
              </button>
              <button
                className="nodex-flow__node-action nodex-flow__node-action--primary"
                disabled={!data.canDraftAddChild || hasActiveAiDraft}
                onClick={() => data.onDraftAddChild()}
                type="button"
              >
                {data.draftAddChildLabel}
              </button>
            </div>
            <div className="nodex-flow__node-action-grid">
              <button
                className="nodex-flow__node-action nodex-flow__node-action--subtle"
                disabled={hasActiveAiDraft}
                onClick={() => data.onDraftAiExplore("question")}
                type="button"
              >
                <LoadingButtonContent
                  loading={isActiveAiExploreAction(
                    data.activeAiDraftAction,
                    "question",
                  )}
                >
                  {data.draftAiExploreQuestionLabel}
                </LoadingButtonContent>
              </button>
              <button
                className="nodex-flow__node-action nodex-flow__node-action--subtle"
                disabled={hasActiveAiDraft}
                onClick={() => data.onDraftAiExplore("risk")}
                type="button"
              >
                <LoadingButtonContent
                  loading={isActiveAiExploreAction(
                    data.activeAiDraftAction,
                    "risk",
                  )}
                >
                  {data.draftAiExploreRiskLabel}
                </LoadingButtonContent>
              </button>
              <button
                className="nodex-flow__node-action nodex-flow__node-action--subtle"
                disabled={hasActiveAiDraft}
                onClick={() => data.onDraftAiExplore("action")}
                type="button"
              >
                <LoadingButtonContent
                  loading={isActiveAiExploreAction(
                    data.activeAiDraftAction,
                    "action",
                  )}
                >
                  {data.draftAiExploreActionLabel}
                </LoadingButtonContent>
              </button>
              <button
                className="nodex-flow__node-action nodex-flow__node-action--subtle"
                disabled={hasActiveAiDraft}
                onClick={() => data.onDraftAiExplore("evidence")}
                type="button"
              >
                <LoadingButtonContent
                  loading={isActiveAiExploreAction(
                    data.activeAiDraftAction,
                    "evidence",
                  )}
                >
                  {data.draftAiExploreEvidenceLabel}
                </LoadingButtonContent>
              </button>
            </div>
          </div>
        ) : null}
        <Handle
          className="nodex-flow__handle"
          isConnectable={false}
          position={Position.Right}
          type="source"
        />
      </div>
    );
  }),
};

export function NodeCanvas(props: {
  tree: TreeNode | null;
  selectedNodeId: string | null;
  viewport: Viewport;
  followSelection: boolean;
  focusMode: "all" | "selection";
  collapsedNodeIds: string[];
  addChildTitle: string;
  activeAiDraftAction: ActiveAiDraftAction | null;
  addChildPlaceholder: string;
  draftAddChildLabel: string;
  draftAiExpandLabel: string;
  draftAiExploreQuestionLabel: string;
  draftAiExploreRiskLabel: string;
  draftAiExploreActionLabel: string;
  draftAiExploreEvidenceLabel: string;
  collapseNodeLabel: string;
  expandNodeLabel: string;
  focusAllLabel: string;
  focusSelectionLabel: string;
  followSelectionLabel: string;
  resetViewLabel: string;
  onSelectNode: (nodeId: string) => void;
  onAddChildTitleChange: (value: string) => void;
  onViewportChange: (viewport: Viewport) => void;
  onFollowSelectionChange: (followSelection: boolean) => void;
  onFocusModeChange: (focusMode: "all" | "selection") => void;
  onToggleCollapse: (nodeId: string) => void;
  onDraftAddChild: () => void;
  onDraftAiExpand: () => void;
  onDraftAiExplore: (by: AiDraftExploreBy) => void;
}) {
  const projected = useMemo(
    () =>
      props.tree
        ? buildCanvasProjection({
            tree: props.tree,
            selectedNodeId: props.selectedNodeId,
            focusMode: props.focusMode,
            collapsedNodeIds: props.collapsedNodeIds,
            addChildTitle: props.addChildTitle,
            activeAiDraftAction: props.activeAiDraftAction,
            addChildPlaceholder: props.addChildPlaceholder,
            draftAddChildLabel: props.draftAddChildLabel,
            draftAiExpandLabel: props.draftAiExpandLabel,
            draftAiExploreQuestionLabel: props.draftAiExploreQuestionLabel,
            draftAiExploreRiskLabel: props.draftAiExploreRiskLabel,
            draftAiExploreActionLabel: props.draftAiExploreActionLabel,
            draftAiExploreEvidenceLabel: props.draftAiExploreEvidenceLabel,
            collapseNodeLabel: props.collapseNodeLabel,
            expandNodeLabel: props.expandNodeLabel,
            onAddChildTitleChange: props.onAddChildTitleChange,
            onToggleCollapse: props.onToggleCollapse,
            onDraftAddChild: props.onDraftAddChild,
            onDraftAiExpand: props.onDraftAiExpand,
            onDraftAiExplore: props.onDraftAiExplore,
          })
        : null,
    [
      props.addChildPlaceholder,
      props.addChildTitle,
      props.activeAiDraftAction,
      props.collapsedNodeIds,
      props.draftAddChildLabel,
      props.draftAiExpandLabel,
      props.draftAiExploreActionLabel,
      props.draftAiExploreEvidenceLabel,
      props.draftAiExploreQuestionLabel,
      props.draftAiExploreRiskLabel,
      props.collapseNodeLabel,
      props.expandNodeLabel,
      props.focusMode,
      props.onAddChildTitleChange,
      props.onDraftAddChild,
      props.onDraftAiExpand,
      props.onDraftAiExplore,
      props.onToggleCollapse,
      props.selectedNodeId,
      props.tree,
    ],
  );

  if (!projected) {
    return (
      <EmptyBox className="m-4">
        先从树里选择一个节点，再打开第一张画布视图。
      </EmptyBox>
    );
  }

  return (
    <div className="nodex-flow">
      <ReactFlowProvider>
        <NodeCanvasSurface
          edges={projected.edges}
          nodes={projected.nodes}
          viewport={props.viewport}
          followSelection={props.followSelection}
          focusMode={props.focusMode}
          focusAllLabel={props.focusAllLabel}
          focusSelectionLabel={props.focusSelectionLabel}
          followSelectionLabel={props.followSelectionLabel}
          resetViewLabel={props.resetViewLabel}
          selectedNodeId={props.selectedNodeId}
          onSelectNode={props.onSelectNode}
          onViewportChange={props.onViewportChange}
          onFollowSelectionChange={props.onFollowSelectionChange}
          onFocusModeChange={props.onFocusModeChange}
        />
      </ReactFlowProvider>
    </div>
  );
}

function NodeCanvasSurface(props: {
  nodes: CanvasFlowNode[];
  edges: Edge[];
  viewport: Viewport;
  followSelection: boolean;
  focusMode: "all" | "selection";
  focusAllLabel: string;
  focusSelectionLabel: string;
  followSelectionLabel: string;
  resetViewLabel: string;
  selectedNodeId: string | null;
  onSelectNode: (nodeId: string) => void;
  onViewportChange: (viewport: Viewport) => void;
  onFollowSelectionChange: (followSelection: boolean) => void;
  onFocusModeChange: (focusMode: "all" | "selection") => void;
}) {
  const typedNodeTypes = nodeTypes;
  const commitViewport = useLatestCallback((viewport: Viewport) => {
    props.onViewportChange(viewport);
  });

  return (
    <ReactFlow<CanvasFlowNode, Edge>
      className="nodex-flow__surface"
      defaultEdgeOptions={{
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 18,
          height: 18,
        },
        style: {
          stroke: "rgba(17, 24, 39, 0.22)",
          strokeWidth: 1.35,
        },
        type: "smoothstep",
      }}
      edges={props.edges}
      defaultViewport={props.viewport}
      maxZoom={1.35}
      minZoom={0.24}
      nodeOrigin={[0.5, 0.5]}
      nodes={props.nodes}
      nodesConnectable={false}
      nodesDraggable={false}
      nodeTypes={typedNodeTypes}
      onMoveEnd={(_event, viewport) => commitViewport(viewport)}
      onNodeClick={(_event, node) => props.onSelectNode(node.id)}
      proOptions={{ hideAttribution: true }}
      selectionOnDrag={false}
      zoomOnDoubleClick={false}
    >
      <Background
        color="rgba(15, 23, 42, 0.12)"
        gap={20}
        size={1.2}
        variant={BackgroundVariant.Dots}
      />
      <Controls position="bottom-right" showInteractive={false} />
      <CanvasViewportPanel
        followSelection={props.followSelection}
        focusMode={props.focusMode}
        focusAllLabel={props.focusAllLabel}
        focusSelectionLabel={props.focusSelectionLabel}
        followSelectionLabel={props.followSelectionLabel}
        nodes={props.nodes}
        onFollowSelectionChange={props.onFollowSelectionChange}
        onFocusModeChange={props.onFocusModeChange}
        onViewportChange={commitViewport}
        resetViewLabel={props.resetViewLabel}
        selectedNodeId={props.selectedNodeId}
      />
      <CanvasExternalViewportSync viewport={props.viewport} />
      <CanvasViewportController
        followSelection={props.followSelection}
        nodes={props.nodes}
        onViewportChange={commitViewport}
        selectedNodeId={props.selectedNodeId}
      />
    </ReactFlow>
  );
}

function CanvasExternalViewportSync(props: { viewport: Viewport }) {
  const reactFlow = useReactFlow<CanvasFlowNode, Edge>();

  useEffect(() => {
    if (!reactFlow.viewportInitialized) {
      return;
    }

    const currentViewport = reactFlow.getViewport();
    if (isSameViewport(currentViewport, props.viewport)) {
      return;
    }

    void reactFlow.setViewport(props.viewport, { duration: 0 });
  }, [
    props.viewport.x,
    props.viewport.y,
    props.viewport.zoom,
    reactFlow,
    reactFlow.viewportInitialized,
  ]);

  return null;
}

function CanvasViewportController(props: {
  followSelection: boolean;
  nodes: CanvasFlowNode[];
  onViewportChange: (viewport: Viewport) => void;
  selectedNodeId: string | null;
}) {
  const reactFlow = useReactFlow<CanvasFlowNode, Edge>();
  const targetNode = props.selectedNodeId
    ? props.nodes.find((node) => node.id === props.selectedNodeId)
    : null;
  const targetMode = !props.nodes.length
    ? "none"
    : targetNode
      ? "node"
      : "fit";
  const targetX = targetNode?.position.x ?? 0;
  const targetY = targetNode?.position.y ?? 0;
  const targetZoom = targetNode?.data.isRoot ? 0.82 : 1.02;
  const targetLayoutKey = targetNode
    ? `${targetNode.id}:${targetX}:${targetY}:${targetZoom}`
    : props.nodes
        .map((node) => `${node.id}:${node.position.x}:${node.position.y}`)
        .join("|");

  useEffect(() => {
    if (
      !props.followSelection ||
      !reactFlow.viewportInitialized ||
      targetMode === "none"
    ) {
      return;
    }

    if (targetMode === "fit") {
      void reactFlow
        .fitView({
          duration: 360,
          maxZoom: 0.96,
          padding: 0.24,
        })
        .then(() => {
          props.onViewportChange(reactFlow.getViewport());
        });
      return;
    }

    void reactFlow
      .setCenter(targetX, targetY, {
        duration: 360,
        zoom: targetZoom,
      })
      .then(() => {
        props.onViewportChange(reactFlow.getViewport());
      });
  }, [
    props.followSelection,
    props.onViewportChange,
    reactFlow,
    reactFlow.viewportInitialized,
    targetLayoutKey,
    targetMode,
    targetX,
    targetY,
    targetZoom,
  ]);

  return null;
}

function CanvasViewportPanel(props: {
  followSelection: boolean;
  focusMode: "all" | "selection";
  focusAllLabel: string;
  focusSelectionLabel: string;
  followSelectionLabel: string;
  nodes: CanvasFlowNode[];
  onFollowSelectionChange: (followSelection: boolean) => void;
  onFocusModeChange: (focusMode: "all" | "selection") => void;
  onViewportChange: (viewport: Viewport) => void;
  resetViewLabel: string;
  selectedNodeId: string | null;
}) {
  const reactFlow = useReactFlow<CanvasFlowNode, Edge>();

  return (
    <Panel position="top-right">
      <div className="nodex-flow__panel">
        <div className="nodex-flow__panel-segment">
          <button
            className="nodex-flow__panel-segment-button"
            data-active={props.focusMode === "all" ? "true" : "false"}
            onClick={() => props.onFocusModeChange("all")}
            type="button"
          >
            {props.focusAllLabel}
          </button>
          <button
            className="nodex-flow__panel-segment-button"
            data-active={props.focusMode === "selection" ? "true" : "false"}
            disabled={!props.selectedNodeId}
            onClick={() => props.onFocusModeChange("selection")}
            type="button"
          >
            {props.focusSelectionLabel}
          </button>
        </div>
        <label className="nodex-flow__panel-toggle">
          <input
            checked={props.followSelection}
            onChange={(event) => props.onFollowSelectionChange(event.target.checked)}
            type="checkbox"
          />
          <span>{props.followSelectionLabel}</span>
        </label>
        <button
          className="nodex-flow__panel-button"
          onClick={() => {
            const targetNode = props.selectedNodeId
              ? props.nodes.find((node) => node.id === props.selectedNodeId)
              : null;

            props.onFollowSelectionChange(true);

            if (!targetNode) {
              void reactFlow.fitView({
                duration: 260,
                maxZoom: 0.96,
                padding: 0.24,
              }).then(() => {
                props.onViewportChange(reactFlow.getViewport());
              });
              return;
            }

            void reactFlow
              .setCenter(targetNode.position.x, targetNode.position.y, {
                duration: 260,
                zoom: targetNode.data.isRoot ? 0.82 : 1.02,
              })
              .then(() => {
                props.onViewportChange(reactFlow.getViewport());
              });
          }}
          type="button"
        >
          {props.resetViewLabel}
        </button>
      </div>
    </Panel>
  );
}

function buildCanvasProjection(input: {
  tree: TreeNode;
  selectedNodeId: string | null;
  focusMode: "all" | "selection";
  collapsedNodeIds: string[];
  addChildTitle: string;
  activeAiDraftAction: ActiveAiDraftAction | null;
  addChildPlaceholder: string;
  draftAddChildLabel: string;
  draftAiExpandLabel: string;
  draftAiExploreQuestionLabel: string;
  draftAiExploreRiskLabel: string;
  draftAiExploreActionLabel: string;
  draftAiExploreEvidenceLabel: string;
  collapseNodeLabel: string;
  expandNodeLabel: string;
  onAddChildTitleChange: (value: string) => void;
  onToggleCollapse: (nodeId: string) => void;
  onDraftAddChild: () => void;
  onDraftAiExpand: () => void;
  onDraftAiExplore: (by: AiDraftExploreBy) => void;
}): {
  nodes: CanvasFlowNode[];
  edges: Edge[];
} {
  const tree =
    input.focusMode === "selection" && input.selectedNodeId
      ? buildFocusedTree(input.tree, input.selectedNodeId) ?? input.tree
      : input.tree;
  const selectedPath = input.selectedNodeId
    ? findPathToNode(tree, input.selectedNodeId)
    : null;
  const selectedAncestorIds = new Set(
    selectedPath?.slice(0, -1).map((node) => node.node.id) ?? [],
  );
  const collapsedNodeIds = new Set(input.collapsedNodeIds);

  const visit = (treeNode: TreeNode, depth: number): CanvasLayoutResult => {
    const isCollapsed =
      collapsedNodeIds.has(treeNode.node.id) &&
      !selectedAncestorIds.has(treeNode.node.id);
    const visibleChildren = isCollapsed ? [] : treeNode.children;
    const childLayouts = packCanvasChildLayouts(
      visibleChildren.map((child) => visit(child, depth + 1)),
    );
    const childYs = childLayouts.map((child) => child.y);
    const y =
      childYs.length > 0
        ? (childYs[0] + childYs[childYs.length - 1]) / 2
        : 0;
    const nodeHeight =
      treeNode.node.id === input.selectedNodeId
        ? NODE_SELECTED_HEIGHT
        : NODE_BASE_HEIGHT;
    const nodeTop = y - nodeHeight / 2;
    const nodeBottom = y + nodeHeight / 2;
    const nodes = childLayouts.flatMap((child) => child.nodes);
    const edges = childLayouts.flatMap((child) => child.edges);

    visibleChildren.forEach((child) => {
      edges.push({
        id: `${treeNode.node.id}->${child.node.id}`,
        source: treeNode.node.id,
        target: child.node.id,
      });
    });

    nodes.push({
      id: treeNode.node.id,
      data: {
        addChildPlaceholder: input.addChildPlaceholder,
        addChildTitle:
          treeNode.node.id === input.selectedNodeId ? input.addChildTitle : "",
        activeAiDraftAction: input.activeAiDraftAction,
        canDraftAddChild:
          treeNode.node.id === input.selectedNodeId &&
          input.addChildTitle.trim().length > 0,
        draftAddChildLabel: input.draftAddChildLabel,
        draftAiExpandLabel: input.draftAiExpandLabel,
        draftAiExploreQuestionLabel: input.draftAiExploreQuestionLabel,
        draftAiExploreRiskLabel: input.draftAiExploreRiskLabel,
        draftAiExploreActionLabel: input.draftAiExploreActionLabel,
        draftAiExploreEvidenceLabel: input.draftAiExploreEvidenceLabel,
        collapseNodeLabel: input.collapseNodeLabel,
        expandNodeLabel: input.expandNodeLabel,
        title: treeNode.node.title,
        kind: treeNode.node.kind,
        childCount: treeNode.children.length,
        isCollapsed,
        isRoot: treeNode.node.parent_id === null,
        onAddChildTitleChange: input.onAddChildTitleChange,
        onToggleCollapse: () => input.onToggleCollapse(treeNode.node.id),
        onDraftAddChild: input.onDraftAddChild,
        onDraftAiExpand: input.onDraftAiExpand,
        onDraftAiExplore: input.onDraftAiExplore,
      },
      position: {
        x: depth * NODE_X_GAP,
        y,
      },
      selected: treeNode.node.id === input.selectedNodeId,
      sourcePosition: Position.Right,
      style: {
        width:
          treeNode.node.parent_id === null ? ROOT_NODE_WIDTH : CHILD_NODE_WIDTH,
      },
      targetPosition: Position.Left,
      type: "mindmap",
    });

    return {
      bottom: Math.max(
        nodeBottom,
        ...childLayouts.map((child) => child.bottom),
      ),
      edges,
      nodes,
      top: Math.min(nodeTop, ...childLayouts.map((child) => child.top)),
      y,
    };
  };

  const layout = visit(tree, 0);

  return {
    nodes: layout.nodes,
    edges: layout.edges,
  };
}

type CanvasLayoutResult = {
  bottom: number;
  edges: Edge[];
  nodes: CanvasFlowNode[];
  top: number;
  y: number;
};

function packCanvasChildLayouts(
  layouts: CanvasLayoutResult[],
): CanvasLayoutResult[] {
  let nextTop: number | null = null;

  return layouts.map((layout) => {
    const shifted =
      nextTop === null ? layout : shiftCanvasLayout(layout, nextTop - layout.top);
    nextTop = shifted.bottom + NODE_VERTICAL_GAP;
    return shifted;
  });
}

function shiftCanvasLayout(
  layout: CanvasLayoutResult,
  offsetY: number,
): CanvasLayoutResult {
  if (offsetY === 0) {
    return layout;
  }

  return {
    bottom: layout.bottom + offsetY,
    edges: layout.edges,
    nodes: layout.nodes.map((node) => ({
      ...node,
      position: {
        ...node.position,
        y: node.position.y + offsetY,
      },
    })),
    top: layout.top + offsetY,
    y: layout.y + offsetY,
  };
}

const VIEWPORT_EPSILON = 0.01;

function isSameViewport(left: Viewport, right: Viewport): boolean {
  return (
    Math.abs(left.x - right.x) < VIEWPORT_EPSILON &&
    Math.abs(left.y - right.y) < VIEWPORT_EPSILON &&
    Math.abs(left.zoom - right.zoom) < VIEWPORT_EPSILON
  );
}

function useLatestCallback<Args extends unknown[]>(
  callback: (...args: Args) => void,
): (...args: Args) => void {
  const callbackRef = useRef(callback);

  useEffect(() => {
    callbackRef.current = callback;
  }, [callback]);

  return useCallback((...args: Args) => callbackRef.current(...args), []);
}

const FOCUS_DESCENDANT_DEPTH = 2;

function findPathToNode(tree: TreeNode, targetId: string): TreeNode[] | null {
  if (tree.node.id === targetId) {
    return [tree];
  }

  for (const child of tree.children) {
    const path = findPathToNode(child, targetId);
    if (path) {
      return [tree, ...path];
    }
  }

  return null;
}

function buildFocusedTree(tree: TreeNode, selectedNodeId: string): TreeNode | null {
  const path = findPathToNode(tree, selectedNodeId);
  if (!path) {
    return null;
  }

  return buildFocusedSubtree(path[0], path, 0);
}

function buildFocusedSubtree(
  treeNode: TreeNode,
  path: TreeNode[],
  pathIndex: number,
): TreeNode {
  const isSelected = pathIndex === path.length - 1;

  if (isSelected) {
    return cloneSubtreeWithDepth(treeNode, FOCUS_DESCENDANT_DEPTH);
  }

  const nextPathNode = path[pathIndex + 1];
  const nextChild = treeNode.children.find(
    (child) => child.node.id === nextPathNode.node.id,
  );

  return {
    ...treeNode,
    children: nextChild ? [buildFocusedSubtree(nextChild, path, pathIndex + 1)] : [],
  };
}

function cloneSubtreeWithDepth(treeNode: TreeNode, depth: number): TreeNode {
  if (depth <= 0) {
    return {
      ...treeNode,
      children: [],
    };
  }

  return {
    ...treeNode,
    children: treeNode.children.map((child) => cloneSubtreeWithDepth(child, depth - 1)),
  };
}

function ChevronDownIcon() {
  return (
    <svg
      aria-hidden="true"
      fill="none"
      height="14"
      viewBox="0 0 16 16"
      width="14"
    >
      <path
        d="m3.5 6.25 4.5 4.5 4.5-4.5"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.8"
      />
    </svg>
  );
}

function isActiveAiExpandAction(action: ActiveAiDraftAction | null): boolean {
  return action?.type === "expand";
}

function isActiveAiExploreAction(
  action: ActiveAiDraftAction | null,
  by: AiDraftExploreBy,
): boolean {
  return action?.type === "explore" && action.by === by;
}

function ChevronRightIcon() {
  return (
    <svg
      aria-hidden="true"
      fill="none"
      height="14"
      viewBox="0 0 16 16"
      width="14"
    >
      <path
        d="m6.25 3.5 4.5 4.5-4.5 4.5"
        stroke="currentColor"
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth="1.8"
      />
    </svg>
  );
}
