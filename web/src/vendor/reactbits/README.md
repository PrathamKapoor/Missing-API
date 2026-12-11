# React Bits components

Copied from the official React Bits registry, TypeScript + CSS variant, and used unmodified apart from the
two-line notice at the top of each file. License: MIT + Commons Clause, see `LICENSE.md`.

| Component | Registry item | Used in |
|---|---|---|
| Aurora | `https://reactbits.dev/r/Aurora-TS-CSS.json` | `web/src/landing/OrbitHero.tsx` (hero background) |
| AnimatedContent | `https://reactbits.dev/r/AnimatedContent-TS-CSS.json` | `web/src/landing/LastSeatCase.tsx` (sample-case reveal), `web/src/components/WorldStrips.tsx` |

Aurora has no dependencies (raw WebGL2). AnimatedContent depends on `gsap`, pinned in `web/package-lock.json`.
