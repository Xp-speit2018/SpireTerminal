SpireTerminal third-party components

SpireHost is adapted from SpireNet and SpireAdvisor. Both projects are by
YuuLuo (MIT, see spirenet.txt). https://github.com/YuuLuo/spire-advisor/tree/v1.9.0

SpireNet v2.2 https://github.com/YuuLuo/spirenet/releases/tag/v2.2
The optional CPU plugin uses ONNX weights converted and quantized by SpireTerminal (G32) and adapted
tokenization and UXGuard code from the local SpireAdvisor 1.9.0 installation.
We distribute the converted models under our reading of the project MIT license.
See spirenet.txt and models.txt for the upstream repository license and input hashes.

RitsuLib https://github.com/BAKAOLC/STS2-RitsuLib
Random Foreseer https://github.com/hotwords123/StS2.RandomForeseer
The terminal uses event prediction and CombatSolver includes modified
Random Foreseer components. See _internal/solver/LICENSE and THIRD_PARTY_NOTICES.md.
Python license is in _internal/LICENSE.txt. UI dependency notices are in app.zip.
The plugin includes NumPy, ONNX Runtime and packaging notices.

Slay the Spire 2 and game content belong to Mega Crit. This unofficial
frontend requires a separate game installation. Third-party repository
licenses do not grant blanket rights to game content.
