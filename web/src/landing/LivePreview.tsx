import { useEffect, useRef, useState } from "react";
import { WORKBENCH } from "./content";

const DESIGN_W = 1280; // the workbench renders at desktop width, scaled to fit the card

/**
 * The running workbench in a frame: not a picture of it. It loads once the section is near the viewport.
 * On wide cards it renders at desktop width and is scaled to fit; on narrow ones it renders at the card's own
 * width, so the workbench's phone layout shows. Every click inside is the real app.
 */
export function LivePreview() {
  const box = useRef<HTMLDivElement>(null);
  const [near, setNear] = useState(false);
  const [size, setSize] = useState({ w: DESIGN_W, h: 800, scale: 1 });

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const fit = () => {
      const r = el.getBoundingClientRect();
      if (r.width >= 700) {
        const scale = r.width / DESIGN_W;
        setSize({ w: DESIGN_W, h: Math.round(r.height / scale), scale });
      } else {
        setSize({ w: Math.round(r.width), h: Math.round(r.height), scale: 1 });
      }
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) {
          setNear(true);
          io.disconnect();
        }
      },
      { rootMargin: "400px 0px" },
    );
    io.observe(el);
    return () => {
      ro.disconnect();
      io.disconnect();
    };
  }, []);

  return (
    <div className="ma-live">
      <div className="ma-live__bar">
        <span className="ma-live__dot" aria-hidden="true" />
        <span>Live preview: the running workbench</span>
        <a href={WORKBENCH} className="ma-live__open">
          Open full size ↗
        </a>
      </div>
      <div className="ma-live__frame" ref={box}>
        {near ? (
          <iframe
            title="The Missing API workbench, running live"
            src={`${WORKBENCH}#case`}
            loading="lazy"
            style={{ width: size.w, height: size.h, transform: `scale(${size.scale})` }}
          />
        ) : (
          <div className="ma-live__wait">Loading the workbench…</div>
        )}
      </div>
    </div>
  );
}
