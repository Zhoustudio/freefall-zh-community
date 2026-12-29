# Third-party notices / 第三方组件

The community release is derived from the MIT-licensed Freefall v0.3.0 repository (see LICENSE and NOTICE.md). The macOS bundle reuses the fixed upstream runtime; it preserves the runtime's Python Software Foundation license in `Contents/Resources/brain/python/lib/python3.13/LICENSE.txt` and all supplied wheel license / notice files in `site-packages`. It also includes the original Freefall MIT license and this notice at the top-level and in the app resources.

PyObjC 13.1's modules have MIT metadata. The shared PyObjC copyright and MIT notice are included with the Cocoa, CoreText and Quartz wheel licenses; it applies also to the other PyObjC 13.1 components in the runtime. PyObjC's bundled libffi and other third-party works retain their own notices. Inspect the package dist-info license metadata before redistributing modified components. No model service account, speech-model weights or private credentials are included by this community release.

The full pinned macOS runtime package list is defined by `scripts/brain-lock.txt` and `pyproject.toml`; Windows/Linux source references and `clients/Cargo.lock` are retained, but no Windows/Linux executable is supplied in this release. Existing optional models and services are subject to their respective licenses and terms.
