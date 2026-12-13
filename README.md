# MotoCut

MotoCut is a Windows desktop app that finds highlights in motorcycle rides and renders vertical clips for manual review and sharing. The interface is in Portuguese (Portugal). Press **F1** for the in-app guide.

## Install on Windows 11 x64

[Windows downloads on GitHub Releases](https://github.com/maximdudai/motocut/releases)

For the v0.23 Windows VM test, download **MotoCUT-Setup.exe** from the pre-release assets. The app fetches the optional OpenCV package automatically when you install Trânsito. The installer is currently unsigned. If Windows blocks it, keep your security settings in place.

1. Run the small online installer (about 2.8 MB). It downloads about 345 MB of verified dependencies including a private Python runtime, Qt, NumPy and FFmpeg. Allow at least 2 GB of free space plus room for exports. No system Python, SDK or command-line setup is needed.
2. Open **MotoCUT** from Start. On first launch, choose optional features or click **Continuar** to edit immediately. You can reopen **Componentes** from the toolbar.
3. **Trânsito** downloads OpenCV 4.11.0 without Intel IPP and NanoDet (about 11 MB). **Ollama** downloads the portable runtime and Qwen3-VL 4B (about 5 GB, allow 10 GB of free space). Each feature is enabled after installation. Downloads contact the component providers. Ride analysis stays local.
4. To update, close MotoCUT and run the new installer. Windows Settings removes the base app. Optional downloads, preferences, history and exports are kept. Installed components live under the installation folder in `extras`, `traffic.onnx` and `OllamaLocal`.

**MotoCUT v0.23 for Windows** · Tested with the Insta360 X4 Air and a Suzuki GSR600 dashboard. Support for other cameras, mounts and dashboards is experimental.

![MotoCUT v0.22 showing the clip library, vertical preview, timeline and selection controls](screenshots/setup.png)

Choose a ride, preview the framing and set the number and duration of clips. MotoCUT ranks moments across the ride and switches between the road and rider views. The library groups clips by export session. Click a clip to play it or press **Ctrl+B** to hide the library.

### Camera and editing controls

| Camera framing | Editing and local analysis |
| --- | --- |
| [![Road view with zoom and manual alignment](screenshots/camera.png)](screenshots/camera.png) | [![Shot preferences, transitions, Ollama and traffic controls](screenshots/settings.png)](screenshots/settings.png) |

These screenshots show the running app with an illustrated demo ride and sample sessions. No recordings are included.

## Requirements for running from source

- Windows 11 x64 and Python 3.12 x64 with the Python launcher. Run **Instalar interface.cmd** once to install PySide6 6.8.3 and NumPy 2.2.6 locally in .runtime/qt.
- FFmpeg and FFprobe on PATH. The tested build is FFmpeg 9.1 with the v360 filter, H.264 encoding (libx264) and AAC. A compatible NVIDIA GPU can accelerate encoding and dashboard decoding. CPU fallbacks are available.
- Free disk space for temporary files and the finished clips.

**No Insta360 SDK, Studio installation or prior stitching is required for supported inputs.** MotoCut reads video streams through FFmpeg. It does not include vendor SDK files. This is an independent project.

## Launch from source

Download or clone this repository into a writable folder. In PowerShell, check the tools and launch the app from that folder.

```powershell
& ".\Instalar interface.cmd"
ffmpeg -version
ffprobe -version
& ".\Abrir MotoCut.ps1"
```

With MotoCut closed, run the launcher once after cloning, upgrading MotoCut or updating Python. It creates **MotoCut.lnk** and a private **.runtime/** directory using unmodified copies of the installed Python windowed executable and runtime DLLs. Keep Python installed. Use the shortcut for subsequent launches. Windows can still display Python in views that read the interpreter’s publisher or file description. If scripts are restricted, open MotoCut.pyw with Python 3.12’s pythonw.exe directly. This fallback uses the normal Python process name.

## Create clips

1. Click **Escolher gravação** and select either the original INSV or a 2:1 equirectangular 360° MP4. Keep the matching LRV next to the INSV with the original camera filenames. The tested layout has two square HEVC video streams and a lower-resolution LRV proxy. Some features require both lens streams.
2. Select a destination outside the checkout. The default is the MotoCut folder under Videos in your home directory.
3. For a compatible INSV, use the **Câmara** tab to check lens orientation and pitch. Start with one 5-second clip by setting both duration fields to 5. Even a short export analyses the ride.
4. Choose **Melhores** for repeatable local results, **Variados** for variety or **Inéditos** to exclude previously used intervals. Use **Ajustar prioridades** to adjust event ranking. **Momentos** accepts timestamps in minutes and seconds.
5. Installed optional analyses start enabled. You can turn either off. If an optional analysis fails, export continues with a warning. Click **Gerar clips**.

Each run exports 1–30 H.264 MP4 clips, 5–60 seconds each, at 1080 × 1920 and 30 fps with audio when available. Equal duration limits give fixed-length clips. Review the results before sharing. MotoCut does not publish them.

## Getting better results

- For the tested handlebar mount, try **Guiador**, **Auto** for the road lens, **20°** pitch, **Centragem · Automática**, **Equilibrado** and a **0.5 s** transition. Start at 10% zoom and try 20–25% if the entire dashboard stays visible. Check the preview after changing the mount.
- Try **Variados** with 4 or 5 clips of 12–30 seconds. Use **Melhores** to compare settings on the same ride. Leave the highest priority for the events you care about. A fixed clip count can include ordinary moments on quiet rides.
- Install both optional tools below for vehicle tracking and visual event checks. Use **Momentos** for brief events you already know about. The results window reports skipped analyses. The first run may take substantially longer than a cached run.
- Review the exported footage yourself. A dark or reflective dashboard can produce too few usable readings to rank speed reliably. Visual labels are suggestions and can be incorrect.

## Clip diversity

The selector groups nearby traffic cues across labels. Seeing a motorcycle during an approach no longer adds a second score. Frequent traffic cues receive less weight, and similar candidates within 90 seconds remain available as backups. This uses timestamps and detector signals, not vehicle identity. Manual incident marks and speed highlights stay separate.

## Front framing

For dual-track INSV recordings, **Centragem** estimates a fixed horizontal and roll correction from five samples of the two red dashboard displays. It requires at least three consistent readings and checks the result at the selected zoom. If detection fails, the original angles are retained. The same correction applies throughout the ride to preserve natural lean. The rider view and speed reader are unchanged.

For INSV files, FFmpeg can use NVIDIA NVDEC for lens checks, alignment samples and rendering, and NVENC for H.264 encoding. Software decoding is retried if hardware decoding fails. Camera projection during export still uses the original FFmpeg filters.

On Windows, compatible high-resolution NV12 / BT.709 frames use the GPU through OpenCL for projection and colour conversion. The graphics driver supplies OpenCL. Playback falls back to CPU processing if unavailable.

The INSV preview opens from the original at 720 × 1280 while alignment runs in the background. Click **Original · HD** to switch to the lighter LRV proxy. Use **Câmara** to compare **Sem correção** and **Ajustado** at the same pitch and zoom. Manual adjustments (±10° per axis) reset to automatic when switching files.

## Optional traffic analysis

Use **Componentes → Trânsito**. The source checkout still uses the upstream wheel with IPP. For manual installation from source, run **Instalar transito.cmd** once from the checkout with internet access. This installs NumPy 2.2.6 and OpenCV Headless 4.11.0.86 into extras/ and downloads the [NanoDet model from OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/object_detection_nanodet). The installer checks the SHA-256 digest before writing traffic.onnx. Restart MotoCut and enable **Trânsito**. Inference runs locally on the CPU.

The detector tracks vehicles and estimates relative motion. It cannot reliably identify police or accidents. A camera turn may look like a vehicle moving sideways. Dashboard readings are optical estimates, not GPS measurements. A rapid speed drop does not establish braking.

## Optional local vision with Ollama

MotoCut uses [Qwen3-VL 4B](https://ollama.com/library/qwen3-vl:4b) for possible collisions, police presence, unexpected hazards and notable scenery. It checks four-frame grids at roughly 20-second intervals and at selected peaks, traffic interactions and manual marks. A manual check can use Ollama even when automatic scanning is off. It can miss brief events.

Use **Componentes → Ollama** in the app. The following manual steps are for a source checkout only.

1. Download the standalone **ollama-windows-amd64.zip** from the [official releases](https://github.com/ollama/ollama/releases/latest). See [Ollama for Windows](https://docs.ollama.com/windows) for GPU-specific libraries. Extract the full archive into **OllamaLocal** next to the repository. Allow space for the runtime, the model (about 3.3 GB) and video exports.
2. Check the layout. The model directory will be populated by the download.

~~~text
Projects/
  motocut/
    MotoCut.pyw
    vision.py
  OllamaLocal/
    ollama.exe
    lib/
    models/
~~~

3. With MotoCut closed, open PowerShell in the repository. Start the dedicated local server in this window. If MotoCut already started it, skip to step 4.

~~~powershell
$env:OLLAMA_HOST = "127.0.0.1:11439"
$env:OLLAMA_MODELS = Join-Path (Resolve-Path ..\OllamaLocal).Path "models"
$env:OLLAMA_NO_CLOUD = "1"
& ..\OllamaLocal\ollama.exe serve
~~~

4. In a second PowerShell window in the repository, download the model once with internet access and verify its name.

~~~powershell
$env:OLLAMA_HOST = "127.0.0.1:11439"
& ..\OllamaLocal\ollama.exe pull qwen3-vl:4b
& ..\OllamaLocal\ollama.exe list
~~~

5. Confirm that the list includes **qwen3-vl:4b**. You can stop the manually started server with Ctrl+C. MotoCut starts it on demand and it can remain running after the app closes. A standard Ollama install on port 11434 alone will not satisfy this configuration. If analysis is unavailable, check the exact model tag, directory layout and port above.

## Data and privacy

- Analysis runs locally. No API key is required. Its model endpoint is 127.0.0.1:11439.
- The output folder may contain pistas.json and per-export projeto.json files. These can reveal source paths, timestamps, manual marks and estimated speeds. Keep them private.
- Preferences are in %LOCALAPPDATA%\MotoCut-GSR600.json. History and analysis caches are in %LOCALAPPDATA%\MotoCut\historico. **Ajustes → Permitir repetir excertos** allows clips to be reused while retaining analysis caches.
- Keep recordings, SDKs, exports, logs, local settings, credentials and installed dependencies outside version control. Only publish reviewed, tracked files.

## Code signing policy

Read the [proposed policy and dependency review](SIGNING.md). The project has no active signing certificate.

## Build the Windows installer

Run **Actions → Windows installer → Run workflow**. The workflow must be present on the default branch. The Windows runner tests the code, builds with Inno Setup 6.7.4, installs into a temporary directory, checks the embedded runtime and uninstalls it. Download the **MotoCUT-Setup** artifact for the EXE, SHA-256 checksum and matching OpenCV ZIP. Keep the matching ZIP on the same release as the installer.

On `main`, selecting the draft option also creates an unpublished GitHub Release for the version in `interface.py`. Review the draft, test the installer and arrange trusted code signing before public distribution. The workflow does not overwrite releases or publish automatically. After the first stable release, the direct download URL is `https://github.com/maximdudai/motocut/releases/latest/download/MotoCUT-Setup.exe`.

For a local build on Windows, use an x64 MSVC developer shell with the Windows SDK, CMake 3.31, Ninja, Python 3.12 and NumPy 2.2.6. Run `./installer/build.ps1` in PowerShell with `dev.txt` set to 0. Output goes to `.build/dist`. Only explicitly listed app files enter the installer. Dependency URLs, versions and SHA-256 digests are pinned in `installer/MotoCUT.iss` and `components.py`. The Ollama model is fetched by tag through the local server.

## Development

Edit **dev.txt** beside MotoCut.pyw, save a single digit and restart the app.

| Value | Mode | Diagnostics under %LOCALAPPDATA%\MotoCut |
| --- | --- | --- |
| 0 | Production (default) | Warnings and errors in motocut.log |
| 1 | Development | DEV title indicator, Python version, processing time, sample counts, cache hits, clip details and error frames in dev.log |

A missing or invalid flag defaults to production. Logs rotate at 500 KB with two backups. Do not share logs without reviewing them. Restore dev.txt to 0 before committing. DEV uses the same preferences and history unless you isolate the process.

Run an isolated development session in a fresh PowerShell window. Choose an output folder under the temporary directory too.

```powershell
$env:LOCALAPPDATA = Join-Path $env:TEMP ("MotoCut-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $env:LOCALAPPDATA | Out-Null
py -3.12 -m compileall -q -l .
py -3.12 -m py_compile MotoCut.pyw
py -3.12 -m unittest test_editorial test_hybrid test_components
py -3.12 MotoCut.pyw
```

The entry point is MotoCut.pyw. interface.py coordinates the PySide6 desktop, hybrid_player.py handles previews, preview_gpu.py provides optional OpenCL acceleration, hybrid_panels.py contains the dialogs and hybrid_widgets.py supplies shared controls and worker jobs. engine.py coordinates probing, selection, caching and export. selection.py and peaks.py score and schedule highlights. dashboard.py, traffic.py, centering.py, vision.py and framing.py handle specialised analysis and transitions.

## Third-party materials

Inter fonts are bundled under the [SIL Open Font License](Inter-OFL.txt). The optional NanoDet model is distributed separately by OpenCV Zoo under [Apache 2.0](NanoDet-LICENSE.txt). Those licenses apply to their respective components. No separate license for MotoCut source code has been selected.
