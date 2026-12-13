# Code signing policy

**Proposed policy for MotoCUT v0.23.** No signing service has been approved or activated. The Windows installer is unsigned. A SHA-256 checksum checks file integrity and does not authenticate the publisher. Keep Windows security protections enabled.

## Scope and responsibility

The proposed author, reviewer of external changes and signing approver is the [repository owner](https://github.com/maximdudai). Confirm these roles and MFA on GitHub and SignPath before applying. Every external contribution requires review. Every release signing request requires explicit approval after matching the source revision, workflow run, product metadata and expected installer contents.

Only MotoCUT installer artifacts built from the reviewed main branch may be submitted. No third-party executable, downloaded dependency, model or driver may be submitted for signing under this project.

## Privacy and installation

Running the online installer contacts Python.org, PyPI file hosting and GitHub release hosting for private runtime dependencies. Selecting optional components contacts PyPI, GitHub or the Ollama registry and their download infrastructure. Providers receive ordinary connection and download metadata. See [PSF privacy](https://www.python.org/privacy/), [GitHub privacy](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) and [Ollama privacy](https://ollama.com/privacy).

Analysis stays local. The vision client uses a loopback server on port 11439. MotoCUT does not upload rides, frames or exports as part of installation or analysis. Windows Settings removes the base installer-managed files. See the [README](README.md) for storage and retained data.

## Readiness checklist

- Resolve the Windows dependency issues below, confirm rights to application assets and adopt an OSI-approved project license. Recheck all dependency notices when updating pins.
- Publish a reviewed, clearly marked unsigned installer release with functionality, checksums, source revision, installation and removal instructions. Link this policy from the release. Do not instruct users to disable security checks.
- Review [SignPath Foundation terms](https://signpath.org/terms) and [apply](https://signpath.org/apply). Ask about the online installer, third-party downloads, optional GPU runtimes and Inno Setup's multi-stage signing. Approval depends on their review.
- After acceptance, add the required attribution to the project and release pages. Configure [GitHub build provenance](https://docs.signpath.io/trusted-build-systems/github), product/version restrictions and manual approval. Grant access only to this repository. Keep credentials outside source control.
- Integrate signing at [Inno Setup compile time](https://jrsoftware.org/ishelp/topic_setup_signtool.htm) so temporary copies and the uninstaller are covered. Signing only the final EXE can leave the Windows startup failure unresolved. Test on a clean Windows machine, verify signatures and timestamps and regenerate the published checksum from the final signed file.

## GPLv3 dependency review

Scope is the current Windows x64 distribution. The repository has no MotoCUT source license yet. Third-party terms continue to apply separately. No exception or relicensing is implied.

| Component | Finding |
| --- | --- |
| Python 3.12.10, NumPy 2.2.6 | [Python license](https://docs.python.org/3.12/license.html), NumPy BSD terms and bundled library notices including the GCC runtime exception. Preserve upstream notices. |
| PySide6, Shiboken and Qt 6.8.3 | [Qt for Python](https://doc.qt.io/qtforpython-6.8/) offers GPLv3. Check bundled plugins and corresponding source obligations before mirroring or bundling binaries. |
| FFmpeg 9.1 essentials | The selected build ships a GPLv3 text. FFmpeg and FFprobe run as separate commands. The installer downloads them from upstream. |
| Inter | Keep the font files and [OFL](Inter-OFL.txt) together under their own terms. |
| NanoDet and Qwen3-VL 4B | [NanoDet](NanoDet-LICENSE.txt) and the inspected [model license](https://ollama.com/library/qwen3-vl:4b/blobs/7339fa418c9a) use Apache 2.0, [compatible with GPLv3](https://apache.org/licenses/GPL-compatibility.html). Recheck model manifests as tags can change. |
| OpenCV headless 4.11.0.86 | **Unresolved.** The Windows installer uses a separate build without IPP. The source checkout still imports the upstream cv2 wheel directly. The [Windows wheel](https://pypi.org/project/opencv-python-headless/4.11.0.86/) includes statically linked binary-only IPP. See LICENSE-3RD-PARTY.txt lines 2990–3010. The Intel terms restrict modification and reverse engineering. A separate download alone does not establish compatibility of a combined work. |
| Ollama 0.40.22 and GPU support | [Ollama source](https://github.com/ollama/ollama/blob/v0.40.22/LICENSE) is MIT. The optional service uses HTTP. NVIDIA libraries in a local installation are separate from that license. Inspect the exact upstream archive and clarify eligibility with SignPath. OpenCL uses the system driver. |
| Inno Setup 6.7.4 | Separate packaging tool with its own [license](https://github.com/jrsoftware/issrc/blob/is-6_7_4/license.txt). Preserve its notices and distinguish installer code from MotoCUT source. |

### Traffic remediation

The installer pipeline builds a minimal OpenCV module from source with WITH_IPP=OFF. Inspect the build configuration, compiled dependencies and license notices, including any bundled codecs. Disabling IPP at runtime does not remove a statically linked library. Compare NanoDet outputs before replacing the pinned wheel in both installation paths. Recheck the [GPLv3 conditions](https://opensource.org/license/gpl-3-0) and Foundation requirements before choosing the project license.
