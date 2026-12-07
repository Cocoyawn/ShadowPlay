# Upstream provenance

Imported from the user's `Cocoyawn/ShadowPlay` repository, directory `module`.

- Source: https://github.com/Cocoyawn/ShadowPlay/tree/main/module
- Pinned commit: `4ded23a64de515beeac86f2c359e37d1d518e9ac`
- Imported: 2026-10-30

The Godot integration publishes full SPB3 occupancy snapshots and consumes receiver status over loopback. The standalone detector still supports JSON contours. Local changes include a magnifier for four-corner calibration, configurable spatial boundary smoothing, and grid temporal filtering for non-model modes. Model mode uses only the current frame at both stages. The local configuration disables spatial boundary smoothing. See the [module README](README.md) for current behavior and parameters.
