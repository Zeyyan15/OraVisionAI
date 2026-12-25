import React, { useState } from 'react';
import { MoveHorizontal } from 'lucide-react';

/** Drawn example, so no patient photograph is shown on the public page. */
function MouthIllustration({ explained = false }: { explained?: boolean }) {
  const upperTeeth = [112, 168, 224, 284, 346, 406, 462, 518];
  const lowerTeeth = [130, 184, 238, 292, 346, 400, 454, 508];

  return (
    <svg viewBox="0 0 640 400" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <rect width="640" height="400" fill="#e7b4ad" />
      <path d="M55 200C120 62 225 45 320 55C415 45 520 62 585 200C525 335 420 358 320 352C220 358 115 335 55 200Z" fill="#6d2f36" />
      <path d="M92 150C160 82 235 76 320 84C405 76 480 82 548 150L548 168C470 126 400 122 320 128C240 122 170 126 92 168Z" fill="#d97b7d" />
      {upperTeeth.map((x, index) => (
        <rect key={x} x={x} y={index === 0 || index === 7 ? 138 : 118} width={index === 3 || index === 4 ? 58 : 50} height={index === 0 || index === 7 ? 54 : 78} rx="19" fill="#fbf6e9" stroke="#d8cdb8" strokeWidth="2" />
      ))}
      <path d="M185 296C215 232 275 240 320 258C365 240 425 232 455 296C415 345 225 345 185 296Z" fill="#c96a73" />
      <path d="M320 262V318" stroke="#a9505c" strokeWidth="3" strokeLinecap="round" opacity=".6" />
      {lowerTeeth.map((x, index) => (
        <rect key={x} x={x} y={index === 0 || index === 7 ? 262 : 286} width="48" height={index === 0 || index === 7 ? 40 : 50} rx="17" fill="#f4eddd" stroke="#d3c7b0" strokeWidth="2" />
      ))}
      <path d="M92 250C170 330 240 340 320 338C400 340 470 330 548 250L548 292C480 362 400 370 320 366C240 370 160 362 92 292Z" fill="#d97b7d" />
      <ellipse cx="437" cy="110" rx="17" ry="12" fill="#f6e3d6" stroke="#b4444f" strokeWidth="4" />
      {explained && (
        <>
          <defs>
            <radialGradient id="compare-heat">
              <stop offset="0" stopColor="#ff2d1f" stopOpacity=".85" />
              <stop offset=".35" stopColor="#ffb000" stopOpacity=".7" />
              <stop offset=".65" stopColor="#38d39f" stopOpacity=".45" />
              <stop offset="1" stopColor="#2456d6" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect width="640" height="400" fill="#12306b" opacity=".38" />
          <ellipse cx="437" cy="112" rx="125" ry="100" fill="url(#compare-heat)" />
          <rect x="398" y="80" width="78" height="62" rx="6" fill="none" stroke="#fff" strokeWidth="3" strokeDasharray="8 6" />
        </>
      )}
    </svg>
  );
}

export function CompareSlider() {
  const [position, setPosition] = useState(50);

  const moveTo = (event: React.PointerEvent<HTMLDivElement>) => {
    const bounds = event.currentTarget.getBoundingClientRect();
    setPosition(Math.round(Math.min(100, Math.max(0, ((event.clientX - bounds.left) / bounds.width) * 100))));
  };

  return (
    <div
      className="compare"
      style={{ '--compare-position': `${position}%` } as React.CSSProperties}
      onPointerDown={(event) => { event.currentTarget.setPointerCapture(event.pointerId); moveTo(event); }}
      onPointerMove={(event) => { if (event.currentTarget.hasPointerCapture(event.pointerId)) moveTo(event); }}
    >
      <div className="compare-layer"><MouthIllustration explained /></div>
      <div className="compare-layer compare-original"><MouthIllustration /></div>
      <span className="compare-label compare-label-left">Original image</span>
      <span className="compare-label compare-label-right">Visual explanation</span>
      {/* Visually hidden range input keeps the slider usable with a keyboard and screen reader. */}
      <input
        className="compare-input"
        type="range"
        min={0}
        max={100}
        value={position}
        onChange={(event) => setPosition(Number(event.target.value))}
        aria-label="Compare the original image with the visual explanation"
        aria-valuetext={`${position}% original image`}
      />
      <span className="compare-divider" aria-hidden="true"><span><MoveHorizontal size={18} /></span></span>
    </div>
  );
}
