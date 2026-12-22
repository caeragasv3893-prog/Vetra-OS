# Optical V3: isolated X11/GLX research source, not a desktop feature

Nothing in this directory is installed, selected or built by the verified V1 recipe, the Live image or its CI. No hardware/device entitlement, release, upgrade, autostart or plugin registration is provided. Do not replace Debian Picom. V2 and the geometry-only V1 source remain unchanged.

**Source lineage.** Both encodings below produce the same Picom source. Choose one, not both. The companion no-external-plugins patch is still required: V3 changes the backend ABI.

| Encoding | Starting source | SHA-256 |
| --- | --- | --- |
| v3-from-upstream.patch (25,803 B) | Untouched Picom 12.5, original tarball 627fa5d7c590df3ba8d2c41eb35d3859f7826bd28fa49e92a0e04fb60ed77904 | cd0bf6088d2185046299c37974b1f674e7f72f87cc3fa85977016e1c8086ae83 |
| v3-after-clear.patch (21,741 B) | The same original tarball with the combined V2 clear patch 941e209e2fbe19f9547d42e4dd11e76fd634b6c1c62c49037503fadc53ecf2b3 applied | ad503b012fc26bb08f6e68bd51ca70b4e958f047bfa34c62da95e2261f185bc3 |

**Design.** The instrumented Gaussian GLX lab applies bounded refraction to tagged native lens rectangles, protects foreground ink with optional inset guard geometry and can refresh damaged pixmaps before presenting. The original targets are physical screen pixels. The experimental switches are VETRA_REFRACTION_LAB=1 (optics) and VETRA_GLX_REFRESH=1 (damage-driven GLX rebind with optics); neither is a production environment setting. Tests use client-property matching requiring the exact active value of _VETRA_GLASS (@ = 1), not just an existing X11 atom. Hints from X11 are not an authentication mechanism. No activation instructions for normal sessions. Do not run these flags on login, lock or private surfaces.

**What passed in the isolated lab:** the compositor owner observed opposite-direction edge displacement on a patterned backdrop (about 7.7 physical pixels near the upper and lower rims); the center displacement and exterior/foreground pixel errors in that fixture were zero. Full-vs-partial damage comparison on the final fixture measured zero maximum channel difference; two disjoint lens areas had an unaffected gap. On six uniform test colors, one aperture in a real test Control Centre exceeded 5:1 for light and dark material. These are specific probes, not a guarantee of application-wide text contrast, physical visual fidelity or hardware performance.

**Release gates remain open:** physical supported-GPU accuracy and frame time; repeated full-shell visibility and per-control contrast over moving, textured content; resize/hotplug/context loss; complete privacy/lock and accessibility behavior and regression-free fallback/boots on supported machines. Earlier forced-software GLX intermittently lost the foreground; a successful lab rebind is not proof that problem is resolved for every backend. No V3 distributable was built or reproducibility-certified by this source-only kit. Keep exactly the stock compositor for ordinary/VM sessions. The separately reviewed native Qt popup lifecycle fix is intentionally not included here.
