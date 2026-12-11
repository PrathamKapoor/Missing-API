# React Bits components

Copied from the official React Bits registry, TypeScript + CSS variant, and used unmodified apart from the
two-line notice at the top of the file. License: MIT + Commons Clause, see `LICENSE.md`.

| Component | Registry item | Used in |
|---|---|---|
| AnimatedContent | `https://reactbits.dev/r/AnimatedContent-TS-CSS.json` | `web/src/components/WorldStrips.tsx` (reveals the situation strips) |
| Grainient | `https://reactbits.dev/r/Grainient-TS-CSS.json` | `web/src/landing/ShaderField.tsx` (crimson field at one edge of the last-seat case; faint red washes behind the modules, modes and results sections) |
| Threads | `https://reactbits.dev/r/Threads-TS-CSS.json` | `web/src/landing/ShaderField.tsx` (red lines leading into the closing action) |

AnimatedContent depends on `gsap`, pinned in `web/package-lock.json`. Grainient and Threads use WebGL2 directly and have no package dependencies.
