# Source sample only: unverified contrast-adaptive glass

**Not built, packaged or selected by the verified optical kit. Not a release or an OS setting.**
On its own the reproducible kit's build has no dependency on this directory; this sample must not be added to the image, compositor selection, CI or desktop defaults.

These interchangeable source representations are for review, not two successive changes:
- `clear-from-upstream.patch`, 11,352 bytes, SHA-256 `941e209e2fbe19f9547d42e4dd11e76fd634b6c1c62c49037503fadc53ecf2b3`, from upstream Picom 12.5 (archive SHA-256 `627fa5d7c590df3ba8d2c41eb35d3859f7826bd28fa49e92a0e04fb60ed77904`).
- `clear-after-refraction.patch`, 5,852 bytes, SHA-256 `61f0a0b0418b53315dd8677ad6981a40f812e681874bd0c0feee26eb6b1c02a8`, from upstream **after** the optical kit's original geometry patch `b53b0746cbe80468f28621b3e1cc4172908167580aef69aa2e6a6e068711066d`. Do not apply it on top of the combined patch.

Both descriptions reconstruct the same source tree. Like the geometry experiment, the sample changes the plugin ABI: it must retain the separate kit's `no-external-plugins.patch` in any future lab build. Do not mix with Debian's binary, headers or external plugins.

## New protocol
`_VETRA_LAB_INK` is exactly one 32-bit X11 CARDINAL. Value 1 lifts the dark backdrop below dark foreground ink; value 2 compresses bright background below light ink. Zero, missing, malformed or unsupported values disable this correction, not the previously requested optical effect. Correction is restricted to the union of tagged lens rectangles of eligible surfaces. No readback to a client. X properties are geometry/display hints, never authorization or a privacy barrier.

## Evidence and limits
Native Vetra Control Centre geometry/refraction was observed at 100% and 150% in an isolated GLX lab. This proves an optical deformation of background pixels only. The original, geometry-only kit separately passed headless upstream unit tests and its two independent builds matched byte for byte. **Those build results do not qualify this variant.**

Forced software GLX sometimes loses the entire foreground during startup. The full-shell, uniform light/dark contrast gate has therefore **not** passed. Do not infer sufficient text contrast from geometry, a screenshot or shader intent. No hardware-GL, accessibility, lock/privacy or end-to-end startup approval for this sample. Keep the stable Debian compositor, blur, fallback and application privacy unchanged until these are independently verified.
