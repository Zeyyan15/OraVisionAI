/**
 * OraVisionAI — Case Image Viewer
 *
 * One large photograph with zoom and drag, and tabs for the detected regions and
 * the saved heatmaps. Zoom is kept when switching tabs so views can be compared.
 */

import React, { useEffect, useRef, useState } from 'react';
import { ImageOff, Maximize, Minus, Plus, ScanSearch, Flame } from 'lucide-react';
import { DetectionItem } from '../../types/screening';
import { Button } from '../ui/Button';
import { formatScore } from '../../utils/review';

export interface Heatmap {
  method: string;
  url?: string;
}

/** Every explanation the classifier supports, in the order shown. */
const METHODS = [
  { id: 'grad_cam', label: 'Grad-CAM' },
  { id: 'grad_cam_plus_plus', label: 'Grad-CAM++' },
  { id: 'layer_cam', label: 'Layer-CAM' },
  { id: 'score_cam', label: 'Score-CAM' },
  { id: 'occlusion_sensitivity', label: 'Occlusion' },
  { id: 'integrated_gradients', label: 'Int. gradients' },
];

interface ImageViewerProps {
  imageKey: string;
  src?: string;
  /** CSS height of the picture area. */
  frameHeight: string;
  detections: DetectionItem[];
  heatmaps: Heatmap[];
  /** The method being created right now, if any. */
  creatingHeatmap: string | null;
  heatmapError: { method: string; message: string } | null;
  onCreateHeatmap: (method: string) => void;
}

const EmptyState: React.FC<{ icon: React.ElementType; title: string; text: string; children?: React.ReactNode }> = ({ icon: Icon, title, text, children }) => (
  <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center">
    <Icon className="h-8 w-8 text-slate-400" aria-hidden="true" />
    <p className="text-base font-semibold text-slate-900">{title}</p>
    <p className="max-w-sm text-sm text-slate-600">{text}</p>
    {children}
  </div>
);

export const ImageViewer: React.FC<ImageViewerProps> = ({ imageKey, src, frameHeight, detections, heatmaps, creatingHeatmap, heatmapError, onCreateHeatmap }) => {
  const [view, setView] = useState('original');
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [frame, setFrame] = useState({ width: 0, height: 0 });
  const [natural, setNatural] = useState<Record<string, { width: number; height: number }>>({});
  const [failed, setFailed] = useState<Record<string, boolean>>({});
  const frameRef = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number } | null>(null);

  const reset = () => { setZoom(1); setPan({ x: 0, y: 0 }); };
  useEffect(reset, [imageKey]);

  useEffect(() => {
    const element = frameRef.current;
    if (!element) return;
    const observer = new ResizeObserver(([entry]) => setFrame({ width: entry.contentRect.width, height: entry.contentRect.height }));
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  const photoTabs = [
    { id: 'original', label: 'Photo' },
    { id: 'regions', label: `Regions (${detections.length})` },
  ];
  const tabs = [...photoTabs, ...METHODS];
  const viewName = tabs.find((tab) => tab.id === view)?.label;

  const tabButton = (tab: { id: string; label: string }, saved = false) => (
    <button
      key={tab.id}
      type="button"
      role="tab"
      aria-selected={view === tab.id}
      onClick={() => setView(tab.id)}
      className={`-mb-px truncate border-b-2 px-2 py-2 text-sm ${
        view === tab.id ? 'border-slate-900 font-semibold text-slate-900' : 'border-transparent text-slate-600 hover:text-slate-900'
      }`}
    >
      {tab.label}
      {saved && <span className="ml-2 inline-block h-2 w-2 rounded-full bg-slate-400 align-middle" title="Saved" aria-label="saved" />}
    </button>
  );

  const isHeatmap = view !== 'original' && view !== 'regions';
  const heatmap = heatmaps.find((item) => item.method === view);
  const url = isHeatmap ? heatmap?.url : src;
  const empty = (view === 'regions' && detections.length === 0) || (isHeatmap && !heatmap);

  const size = url ? natural[url] : undefined;
  const scale = size && frame.width ? Math.min(frame.width / size.width, frame.height / size.height) : 0;
  const change = (next: number) => {
    const value = Math.min(4, Math.max(1, next));
    setZoom(value);
    if (value === 1) setPan({ x: 0, y: 0 });
  };

  return (
    <section className="rounded-lg border border-slate-200 bg-white p-4" aria-label="Case photograph">
      <div className="pb-4">
        {/* Eight views in an even grid, so every heatmap type is always visible. */}
        <div className="grid grid-cols-2 border-b border-slate-200 sm:grid-cols-4" role="tablist" aria-label="Image views">
          {photoTabs.map((tab) => tabButton(tab))}
          {METHODS.map((method) => tabButton(method, heatmaps.some((item) => item.method === method.id)))}
        </div>
      </div>

      <div className="relative">
      <div
        ref={frameRef}
        role="tabpanel"
        aria-label={viewName}
        className={`relative select-none overflow-hidden rounded-md bg-slate-100 ${zoom > 1 && !empty ? 'cursor-grab touch-none active:cursor-grabbing' : ''}`}
        style={{ height: frameHeight }}
        onDoubleClick={() => !empty && change(zoom > 1 ? 1 : 2)}
        onPointerDown={(event) => {
          if (zoom <= 1 || empty) return;
          event.currentTarget.setPointerCapture(event.pointerId);
          drag.current = { x: event.clientX - pan.x, y: event.clientY - pan.y };
        }}
        onPointerMove={(event) => drag.current && setPan({ x: event.clientX - drag.current.x, y: event.clientY - drag.current.y })}
        onPointerUp={() => { drag.current = null; }}
        onPointerCancel={() => { drag.current = null; }}
      >
        {view === 'regions' && detections.length === 0 ? (
          <EmptyState icon={ScanSearch} title="No regions detected" text="The detector did not mark anything on this photograph. Examine the original image." />
        ) : isHeatmap && !heatmap ? (
          creatingHeatmap === view ? (
            <div className="flex h-full animate-pulse flex-col items-center justify-center bg-slate-200 p-4 text-center" role="status">
              <p className="text-sm font-semibold text-slate-700">Creating the {viewName} heatmap…</p>
              <p className="text-sm text-slate-600">This can take a couple of minutes. You can keep writing your notes.</p>
            </div>
          ) : (
            <EmptyState icon={Flame} title={`No ${viewName} heatmap yet`} text="Show which parts of the photograph most influenced the leading AI category.">
              <Button type="button" variant="outline" size="sm" className="!rounded-md !text-sm !font-semibold" disabled={Boolean(creatingHeatmap)} onClick={() => onCreateHeatmap(view)}>
                Create heatmap
              </Button>
              {creatingHeatmap && <p className="text-sm text-slate-600">Another heatmap is being created.</p>}
              {heatmapError?.method === view && <p role="alert" className="text-sm text-rose-700">{heatmapError.message}</p>}
            </EmptyState>
          )
        ) : url && failed[url] ? (
          <EmptyState icon={ImageOff} title="Image unavailable" text="It could not be loaded from storage. Reload the page to try again." />
        ) : (
          <>
            {(!url || !scale) && <div className="absolute inset-0 animate-pulse bg-slate-200" role="status" aria-label="Loading image" />}
            {url && (
              <div
                className="absolute left-1/2 top-1/2"
                style={{
                  width: size ? size.width * scale : 0,
                  height: size ? size.height * scale : 0,
                  transform: `translate(-50%, -50%) translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                }}
              >
                <img
                  key={url}
                  src={url}
                  alt={view === 'original' ? 'Oral photograph' : `Oral photograph, ${viewName}`}
                  draggable={false}
                  className="block h-full w-full max-w-none"
                  // Boxes and heatmaps use the stored pixels, so camera rotation is ignored for them.
                  style={view === 'original' ? undefined : { imageOrientation: 'none' }}
                  onLoad={(event) => {
                    const { naturalWidth: width, naturalHeight: height } = event.currentTarget;
                    setNatural((all) => ({ ...all, [url]: { width, height } }));
                  }}
                  onError={() => setFailed((all) => ({ ...all, [url]: true }))}
                />
                {view === 'regions' && detections.map((item, index) => (
                  <div
                    key={index}
                    data-testid="region-box"
                    className="absolute border-2 border-cyan-400"
                    style={{
                      left: `${item.bbox.x_min * 100}%`,
                      top: `${item.bbox.y_min * 100}%`,
                      width: `${(item.bbox.x_max - item.bbox.x_min) * 100}%`,
                      height: `${(item.bbox.y_max - item.bbox.y_min) * 100}%`,
                    }}
                  >
                    <span className="absolute left-0 top-0 bg-slate-900 px-2 text-sm font-semibold text-white">
                      {index + 1} · {formatScore(item.confidence)}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
        {!empty && (
          <div className="absolute bottom-2 right-2 flex items-center gap-2 rounded-md border border-slate-200 bg-white p-2 shadow-sm">
            {[
              { label: 'Zoom out', icon: Minus, action: () => change(zoom - 0.5), disabled: zoom <= 1 },
              { label: 'Zoom in', icon: Plus, action: () => change(zoom + 0.5), disabled: zoom >= 4 },
              { label: 'Fit to view', icon: Maximize, action: reset, disabled: zoom === 1 },
            ].map(({ label, icon: Icon, action, disabled }) => (
              <button key={label} type="button" aria-label={label} title={label} onClick={action} disabled={disabled}
                className="rounded-lg border border-slate-200 bg-white p-2 text-slate-700 disabled:opacity-40">
                <Icon className="h-4 w-4" aria-hidden="true" />
              </button>
            ))}
            <span className="w-12 text-right text-sm tabular-nums text-slate-600" aria-live="polite">{Math.round(zoom * 100)}%</span>
          </div>
        )}
        {isHeatmap && heatmap && (
          <p className="pointer-events-none absolute left-2 top-2 rounded-lg bg-white/90 px-2 py-2 text-sm text-slate-700">
            Warm colours show model influence, not lesion margins.
          </p>
        )}
      </div>
    </section>
  );
};
