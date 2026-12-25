import React, { useEffect, useRef } from 'react';

/** A line in the page margin that fills as the reader scrolls through its content. */
export function TracingBeam({ children }: { children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    let frame = 0;
    const update = () => {
      frame = 0;
      const { top, height } = element.getBoundingClientRect();
      const page = document.documentElement;
      // The last section may never reach the reading line, so finish at the page end.
      const atPageEnd = window.scrollY > 0 && window.scrollY + window.innerHeight >= page.scrollHeight - 2;
      const progress = atPageEnd ? 1 : Math.min(1, Math.max(0, (window.innerHeight * 0.7 - top) / height));
      element.style.setProperty('--trace', progress.toFixed(4));
    };
    const schedule = () => { if (!frame) frame = requestAnimationFrame(update); };

    update();
    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', schedule);
      window.removeEventListener('resize', schedule);
    };
  }, []);

  return (
    <div ref={ref} className="tracing-beam">
      <div className="tracing-beam-track" aria-hidden="true"><span className="tracing-beam-fill" /><span className="tracing-beam-dot" /></div>
      {children}
    </div>
  );
}
