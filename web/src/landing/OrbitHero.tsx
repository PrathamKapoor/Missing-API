import { useCallback, useEffect, useRef, useState, type CSSProperties, type PointerEvent as ReactPointerEvent } from 'react';
import Aurora from '../vendor/reactbits/Aurora';
import { DECISION_POS, EDGES, NODES, ORBITS, edgeFor, type ArchNode, type NodeId } from './architecture';

type Mode = 'calm' | 'focus' | 'diagram';

/** Orbit radii in percent of the scene's width and height. */
const RADII: [number, number][] = [[21, 16], [34, 28], [47, 41]];
/** Drift in degrees per second; the orbits turn slowly and in different directions. */
const DRIFT = [4, -2.4, 1.5];
/** How close (in percent of the scene) the pointer must come to an orbit before it focuses. */
const APPROACH = 9;

function useMedia(query: string) {
  const [match, setMatch] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const on = () => setMatch(mq.matches);
    mq.addEventListener('change', on);
    return () => mq.removeEventListener('change', on);
  }, [query]);
  return match;
}

/** True only for hardware WebGL2. Software rasterisers expose WebGL2 but draw Aurora at about 150 ms a frame,
 * so they get the static gradient instead. */
function hasWebGL2() {
  try {
    const gl = document.createElement('canvas').getContext('webgl2');
    if (!gl) return false;
    const info = gl.getExtension('WEBGL_debug_renderer_info');
    const renderer = info ? String(gl.getParameter(info.UNMASKED_RENDERER_WEBGL)) : '';
    gl.getExtension('WEBGL_lose_context')?.loseContext();
    return !/swiftshader|llvmpipe|softpipe|software|basic render/i.test(renderer);
  } catch {
    return false;
  }
}

function orbitPos(n: ArchNode, phase: number[]): [number, number] {
  const [rx, ry] = RADII[n.orbit];
  const a = ((n.angle + phase[n.orbit]) * Math.PI) / 180;
  return [50 + rx * Math.cos(a), 50 + ry * Math.sin(a)];
}

const byId = new Map(NODES.map((n) => [n.id, n]));

/** Labels near the scene's sides grow inward so they never leave the scene. */
const anchor = (x: number) => (x < 30 ? 'start' : x > 85 ? 'end' : 'center');

export function OrbitHero() {
  const reduced = useMedia('(prefers-reduced-motion: reduce)');
  const narrow = useMedia('(max-width: 760px)');
  // Touch targets hold still; on touch screens only the background light moves.
  const coarse = useMedia('(pointer: coarse)');
  const [webgl] = useState(hasWebGL2);
  const [chosenMode, setMode] = useState<Mode>('calm');
  // Reduced motion always shows the stable diagram.
  const mode: Mode = reduced ? 'diagram' : chosenMode;
  const [orbit, setOrbit] = useState<number | null>(null);
  const [selected, setSelected] = useState<NodeId | null>(null);
  const [pinned, setPinned] = useState(false);
  const [onscreen, setOnscreen] = useState(true);

  const sectionRef = useRef<HTMLElement>(null);
  const sceneRef = useRef<HTMLDivElement>(null);
  const nodeRefs = useRef(new Map<NodeId, HTMLButtonElement>());
  const phase = useRef([0, 0, 0]);
  const frame = useRef(0);

  // Pause the drift (and let Aurora pause itself) while the hero is off screen.
  useEffect(() => {
    const el = sectionRef.current;
    if (!el) return undefined;
    const io = new IntersectionObserver(([entry]) => setOnscreen(entry.isIntersecting), { threshold: 0 });
    io.observe(el);
    return () => io.disconnect();
  }, []);

  // The drift writes positions straight to the nodes so React does not re-render every frame.
  useEffect(() => {
    if (mode !== 'calm' || reduced || coarse || !onscreen) return undefined;
    let raf = 0;
    let last = performance.now();
    const tick = (now: number) => {
      const dt = Math.min(now - last, 64) / 1000;
      last = now;
      if (!document.hidden) {
        phase.current = phase.current.map((p, i) => p + DRIFT[i] * dt);
        for (const n of NODES) {
          const el = nodeRefs.current.get(n.id);
          if (!el) continue;
          const [x, y] = orbitPos(n, phase.current);
          el.style.setProperty('--x', x.toFixed(3));
          el.style.setProperty('--y', y.toFixed(3));
        }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [mode, reduced, coarse, onscreen]);

  const pos = useCallback(
    (n: ArchNode): [number, number] => {
      if (mode === 'diagram') {
        const [x, y] = narrow ? n.narrow : n.wide;
        return [x * 100, y * 100];
      }
      return orbitPos(n, phase.current);
    },
    [mode, narrow],
  );

  const calm = useCallback(() => {
    setMode('calm');
    setOrbit(null);
    setSelected(null);
    setPinned(false);
  }, []);

  // A narrow scene has no room to label an orbit in place, so a tap opens the diagram with the choice lit.
  const choose = useCallback((id: NodeId, pin: boolean) => {
    setSelected(id);
    setOrbit(byId.get(id)!.orbit);
    setMode((m) => (m === 'diagram' || narrow ? 'diagram' : 'focus'));
    if (pin) setPinned(true);
  }, [narrow]);

  // Pointer approach: the nearest orbit focuses and the nearest point on it is selected.
  const onPointerMove = (e: ReactPointerEvent) => {
    if (e.pointerType === 'touch' || pinned || narrow || mode === 'diagram') return;
    const { clientX, clientY } = e;
    cancelAnimationFrame(frame.current);
    frame.current = requestAnimationFrame(() => {
      const box = sceneRef.current?.getBoundingClientRect();
      if (!box || !box.width || !box.height) return;
      const px = ((clientX - box.left) / box.width) * 100;
      const py = ((clientY - box.top) / box.height) * 100;
      const dist = RADII.map(([rx, ry]) => Math.abs(Math.hypot((px - 50) / rx, (py - 50) / ry) - 1) * Math.min(rx, ry));
      let best = dist.indexOf(Math.min(...dist));
      // Hysteresis: a focused orbit stays focused until the pointer is clearly nearer another one or well away.
      if (mode === 'focus' && orbit !== null && dist[orbit] < dist[best] + 3) best = orbit;
      if (dist[best] > (mode === 'focus' ? APPROACH * 1.5 : APPROACH)) {
        if (mode === 'focus') calm();
        return;
      }
      const near = NODES.filter((n) => n.orbit === best)
        .map((n) => {
          const [x, y] = orbitPos(n, phase.current);
          return { n, d: Math.hypot(px - x, py - y) };
        })
        .sort((a, b) => a.d - b.d)[0];
      if (best !== orbit) setOrbit(best);
      if (near.n.id !== selected) setSelected(near.n.id);
      if (mode !== 'focus') setMode('focus');
    });
  };

  const onPointerLeave = () => {
    cancelAnimationFrame(frame.current);
    if (!pinned && mode === 'focus') calm();
  };

  useEffect(() => () => cancelAnimationFrame(frame.current), []);

  const edge = selected ? edgeFor(selected) : null;
  const lit = new Set<NodeId>(edge ? [edge.from, edge.to] : []);
  const showAll = mode === 'diagram';
  const sel = selected ? byId.get(selected)! : null;
  const decision = mode === 'diagram' ? (narrow ? DECISION_POS.narrow : DECISION_POS.wide).map((v) => v * 100) : [50, 50];

  return (
    <section
      ref={sectionRef}
      className="hero"
      aria-labelledby="hero-title"
      data-background={webgl && !reduced ? 'aurora' : 'static'}
      onPointerMove={onPointerMove}
      onPointerLeave={onPointerLeave}
    >
      <div className="hero-backdrop" aria-hidden="true">
        {webgl && !reduced && (
          <Aurora
            colorStops={['#0d2f33', '#72D8BF', '#16263d']}
            amplitude={0.7}
            blend={0.55}
            speed={0.32}
            brightness={0.55}
            opacity={0.62}
            mouseInteraction={false}
            paused={!onscreen}
            className="hero-aurora"
          />
        )}
      </div>

      <div className="hero-copy">
        <p className="kicker">The Missing API · evidence workbench</p>
        <h1 id="hero-title">Could the agent have known?</h1>
        <p className="hero-sub">
          The Missing API shows when two decisions look identical to an AI and tests which permitted lookup would tell them
          apart.
        </p>
        <div className="hero-actions">
          <a className="cta" href="/workbench">
            Open the workbench
          </a>
          <a className="text-link" href="#case">
            See the last-seat case
          </a>
        </div>
      </div>

      <figure className="orb" data-mode={mode} aria-labelledby="orb-title">
        <figcaption className="orb-head">
          <span id="orb-title" className="mono">
            Fig. 1 · How a finding is made
            {orbit !== null && mode === 'focus' && <span className="orbit-name"> · {ORBITS[orbit].name}</span>}
          </span>
          <span className="orb-controls">
            <button
              type="button"
              className="chip"
              aria-pressed={mode === 'diagram'}
              onClick={() => (mode === 'diagram' && !reduced ? calm() : setMode('diagram'))}
            >
              {mode === 'diagram' && !reduced ? 'Hide architecture' : 'Show architecture'}
            </button>
            <button type="button" className="chip ghost" onClick={calm} disabled={mode !== 'diagram' && !selected}>
              Reset
            </button>
          </span>
        </figcaption>

        <div
          ref={sceneRef}
          className="orb-scene"
          onClick={(e) => {
            if (e.target === e.currentTarget) {
              setPinned(false);
              if (mode === 'focus') calm();
              else setSelected(null);
            }
          }}
          onKeyDown={(e) => {
            if (e.key === 'Escape') calm();
          }}
        >
          <svg className="orb-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
            {RADII.map(([rx, ry], k) => (
              <ellipse
                key={k}
                cx="50"
                cy="50"
                rx={rx}
                ry={ry}
                className="orbit"
                data-focus={orbit === k && mode !== 'diagram'}
                vectorEffect="non-scaling-stroke"
              />
            ))}
            {showAll &&
              EDGES.map((e2) => {
                const [x1, y1] = pos(byId.get(e2.from)!);
                const [x2, y2] = pos(byId.get(e2.to)!);
                const on = edge && e2.from === edge.from && e2.to === edge.to;
                return (
                  <line key={`${e2.from}-${e2.to}`} x1={x1} y1={y1} x2={x2} y2={y2} className="edge" data-on={!!on}
                    vectorEffect="non-scaling-stroke" />
                );
              })}
            {!showAll && edge && (() => {
              const [x1, y1] = pos(byId.get(edge.from)!);
              const [x2, y2] = pos(byId.get(edge.to)!);
              return <line x1={x1} y1={y1} x2={x2} y2={y2} className="edge" data-on="true" vectorEffect="non-scaling-stroke" />;
            })()}
          </svg>

          <div className="decision" data-anchor={mode === 'diagram' ? anchor(decision[0]) : 'center'} style={{ '--x': decision[0], '--y': decision[1] } as CSSProperties}>
            <span className="mono">The decision</span>
            NV 417, last seat: Ines or Tomas?
          </div>

          {NODES.map((n) => {
            const [x, y] = pos(n);
            const labelled = showAll || (mode === 'focus' && n.orbit === orbit) || lit.has(n.id);
            return (
              <button
                key={n.id}
                ref={(el) => {
                  if (el) nodeRefs.current.set(n.id, el);
                  else nodeRefs.current.delete(n.id);
                }}
                type="button"
                className="node"
                data-labelled={labelled}
                data-anchor={labelled ? anchor(x) : 'center'}
                data-lit={lit.has(n.id)}
                data-selected={selected === n.id}
                aria-pressed={selected === n.id}
                aria-describedby="orb-caption"
                style={{ '--x': x.toFixed(3), '--y': y.toFixed(3) } as CSSProperties}
                onClick={() => choose(n.id, true)}
                onFocus={() => choose(n.id, true)}
                onPointerEnter={(e) => {
                  if (e.pointerType !== 'touch' && mode === 'diagram' && !pinned) choose(n.id, false);
                }}
              >
                <span className="dot" aria-hidden="true" />
                <span className="node-label">{n.label}</span>
              </button>
            );
          })}
        </div>

        <p id="orb-caption" className="orb-caption" aria-live="polite">
          {sel && edge ? (
            <>
              <span className="mono edge-name">
                {byId.get(edge.from)!.label} → {byId.get(edge.to)!.label}
              </span>
              <span className="edge-sentence">{edge.sentence}</span>
              <span className="mono edge-path">
                {sel.label}: {sel.role} · <code>{sel.path}</code>
              </span>
            </>
          ) : mode === 'diagram' ? (
            <span className="edge-sentence">
              {NODES.length} components of the service. Point at one, tap it, or tab to it to see what it depends on.
            </span>
          ) : (
            <span className="edge-sentence">
              {narrow
                ? 'Tap a point, or press Show architecture, to see the components behind each finding.'
                : 'Move toward an orbit, tap a point, or press Show architecture to see the components behind each finding.'}
            </span>
          )}
        </p>
      </figure>
    </section>
  );
}
