import { useLayoutEffect, useRef, useState, type RefObject } from "react";

// Past this many pixels of scroll the bar condenses into a centred pill.
const THRESHOLD = 20;
// A spring with stiffness 200, damping 30 and mass 1, sampled into CSS linear() easing.
// It settles in about 760 ms without overshoot. nav-morph.css uses the same curve.
export const SPRING_MS = 760;
export const SPRING_EASING =
  "linear(0, 0.0323, 0.1037, 0.1932, 0.288, 0.3805, 0.4689, 0.5465, 0.6152, 0.675, 0.7266, 0.7707, " +
  "0.809, 0.8405, 0.867, 0.8892, 0.9079, 0.9234, 0.9367, 0.9474, 0.9564, 0.9638, 0.97, 0.9753, 0.9795, " +
  "0.983, 0.9859, 0.9883, 0.9903, 0.992, 0.9934, 0.9945, 0.9955, 0.9962, 0.9969, 0.9974, 0.9979, 0.9982, " +
  "0.9985, 0.9988, 1)";

const reducedMotion = () =>
  typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Tracks whether the page has scrolled past the threshold and animates the bar's width
 * between its full and compact sizes. CSS cannot transition to `width: fit-content`, so the
 * bar is measured in both states (FLIP) and the width change runs as a Web Animation.
 * Padding, height, colour and blur use CSS transitions on the same spring curve.
 */
export function useCompactNav(bar: RefObject<HTMLElement | null>) {
  const [compact, setCompact] = useState(() => typeof window !== "undefined" && window.scrollY > THRESHOLD);
  const previous = useRef(compact);
  const morph = useRef<Animation | null>(null);

  useLayoutEffect(() => {
    // React skips the render when the value has not changed, so no frame throttling is needed.
    const read = () => setCompact(window.scrollY > THRESHOLD);
    window.addEventListener("scroll", read, { passive: true });
    read();
    return () => window.removeEventListener("scroll", read);
  }, []);

  useLayoutEffect(() => {
    const el = bar.current;
    if (!el || previous.current === compact) return;
    previous.current = compact;
    if (reducedMotion() || typeof el.animate !== "function") return;

    // The DOM already shows the new state. Measure it without transitions, then the old one.
    // A quick scroll reversal starts from wherever the running morph has got to.
    const midway = morph.current ? el.getBoundingClientRect().width : null;
    morph.current?.cancel();
    morph.current = null;
    el.classList.remove("is-morphing");
    el.style.removeProperty("width");
    el.classList.add("is-measuring");
    const to = el.getBoundingClientRect().width;
    el.setAttribute("data-compact", String(!compact));
    const from = midway ?? el.getBoundingClientRect().width;
    // Re-enable transitions while the old state is showing, then switch, so CSS animates from old to new.
    el.classList.remove("is-measuring");
    void el.offsetWidth;
    el.setAttribute("data-compact", String(compact));
    if (Math.abs(to - from) < 1) return;
    // Pin the start width inline: a just-created animation can miss the next frame, which would
    // flash the final width once before the morph starts.
    el.style.setProperty("width", `${from}px`);
    const animation = el.animate([{ width: `${from}px` }, { width: `${to}px` }], {
      duration: SPRING_MS,
      easing: SPRING_EASING,
      fill: "forwards",
    });
    morph.current = animation;
    el.classList.add("is-morphing");
    animation.onfinish = () => {
      if (morph.current !== animation) return;
      morph.current = null;
      el.classList.remove("is-morphing");
      el.style.removeProperty("width");
      animation.cancel();
    };
  }, [bar, compact]);

  return compact;
}
