import { useLayoutEffect, useRef, useState } from "react";
import { VERDICTS } from "./content";
import { ShaderField } from "./ShaderField";
import { MarkIcon, TerminalIcon } from "./Icons";

/**
 * Click-driven looping strip: clicking a card centres it and swaps the
 * detail panel. Here each card is a result the product can return; the "quote" is the product's own output
 * text, never a person's words. The list is rendered three times so the strip can loop both ways.
 */
const N = VERDICTS.length;
const LOOPED = [...VERDICTS, ...VERDICTS, ...VERDICTS];

export function Verdicts() {
  const [pos, setPos] = useState(N); // index into LOOPED; the middle copy is the resting range
  const [x, setX] = useState(0);
  const [animate, setAnimate] = useState(false);
  const viewport = useRef<HTMLDivElement>(null);
  const cards = useRef<(HTMLButtonElement | null)[]>([]);
  const v = VERDICTS[pos % N];

  useLayoutEffect(() => {
    const centre = () => {
      const el = cards.current[pos];
      const vp = viewport.current;
      if (!el || !vp) return;
      setX(vp.clientWidth / 2 - (el.offsetLeft + el.offsetWidth / 2));
    };
    centre();
    window.addEventListener("resize", centre);
    return () => window.removeEventListener("resize", centre);
  }, [pos]);

  return (
    <section id="verdicts" className="ma-section ma-has-wash">
      <ShaderField kind="grainient" tone="wash" className="ma-wash ma-wash--verdicts" />
      <div className="ma-heading ma-heading--center">
        <h2>Every result has a name.</h2>
        <p>What the checker, the search and replay report.</p>
      </div>
      {/* Older engines without overflow: clip still scroll a clipped box on focus; undo that so the transform alone positions the strip. */}
      <div className="ma-people" ref={viewport} onScroll={(e) => e.currentTarget.scrollTo({ left: 0 })}>
        <div
          className="ma-people__track"
          style={{ transform: `translateX(${x}px)`, transition: animate ? undefined : "none" }}
          onTransitionEnd={(e) => {
            if (e.target !== e.currentTarget) return;
            if (pos < N || pos >= 2 * N) {
              setAnimate(false);
              setPos((pos % N) + N);
            }
          }}
        >
          {LOOPED.map((p, i) => (
            <button
              key={`${p.name}-${i}`}
              ref={(el) => {
                cards.current[i] = el;
              }}
              type="button"
              className="ma-person"
              data-active={i === pos}
              aria-pressed={i === pos}
              tabIndex={i >= N && i < 2 * N ? 0 : -1}
              aria-hidden={i < N || i >= 2 * N ? true : undefined}
              onClick={() => {
                setAnimate(true);
                setPos(i);
              }}
            >
              <span className="ma-person__avatar" aria-hidden="true">
                {p.name.startsWith("exit") ? p.name.slice(-1) : p.name.slice(0, 1)}
              </span>
              <span>
                {p.name}
                <span className="ma-person__handle">{p.by}</span>
                <span className="ma-person__role">{p.role}</span>
              </span>
            </button>
          ))}
        </div>
      </div>
      <div className="ma-testimonial" aria-live="polite">
        <div className="ma-testimonial__facts">
          <div className="ma-testimonial__label">Reported as:</div>
          <div className="ma-testimonial__fact">
            <span className="ma-badge">
              <MarkIcon width={16} height={16} />
              {v.feature}
            </span>
            <p>{v.featureText}</p>
          </div>
          <div className="ma-testimonial__label">Where it shows:</div>
          <div className="ma-testimonial__fact">
            <span className="ma-badge">
              <TerminalIcon width={16} height={16} />
              {v.output}
            </span>
            <p>{v.outputText}</p>
          </div>
        </div>
        <p className="ma-testimonial__quote">
          {v.quote[0]}
          <span>{v.quote[1]}</span>
          {v.quote[2]}
        </p>
      </div>
    </section>
  );
}
