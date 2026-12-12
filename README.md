# MotoCut

MotoCut is a Windows desktop app that finds highlights in motorcycle rides and renders vertical clips for manual review and sharing. The interface is in Portuguese (Portugal). Press **F1** for the in-app guide.

**Development preview · 0.15** — Tested with a specific Insta360 X4 Air recording layout and a Suzuki GSR600 dashboard. Support for other cameras, mounts and dashboards is experimental.

## Screenshots

| Set up a ride | Choose highlight priorities |
| --- | --- |
| [![MotoCut 0.15 configured to export four clips of 12 to 30 seconds from a sample ride](screenshots/setup.png)](screenshots/setup.png) | [![MotoCut 0.15 showing the four priority levels for all 15 event types](screenshots/priorities.png)](screenshots/priorities.png) |

Select either screenshot to view it at full size. The recording name and paths are examples.

## Requirements

- Windows 11 x64 and Python 3.12 x64 with Tkinter and the Python launcher.
- FFmpeg and FFprobe on PATH. The tested build is FFmpeg 9.1 with the v360 filter, H.264 encoding (libx264) and AAC. A compatible NVIDIA GPU can accelerate encoding and dashboard decoding. CPU fallbacks are available.
- Free disk space for temporary files and the finished clips.

**No Insta360 SDK, Studio installation or prior stitching is required for supported inputs.** MotoCut reads video streams through FFmpeg. It does not include vendor SDK files. This is an independent project.

## Quick start

Download or clone this repository into a writable folder. In PowerShell, check the tools and launch the app from that folder.

```powershell
py -3.12 -c "import tkinter; print(tkinter.TkVersion)"
ffmpeg -version
ffprobe -version
& ".\Abrir MotoCut.ps1"
```

The launcher creates and opens a local shortcut using pythonw.exe. If PowerShell scripts are restricted, open MotoCut.pyw with Python 3.12's pythonw.exe directly.

1. Click **Escolher ficheiro** and select either the original INSV or a 2:1 equirectangular 360° MP4. Keep the matching LRV next to the INSV with the original camera filenames. The tested layout has two square HEVC video streams and a lower-resolution LRV proxy. Some features require both lens streams.
2. Select a destination outside the checkout. The default is the MotoCut folder under Videos in your home directory.
3. For a compatible INSV, use **Comparar enquadramentos** to check lens orientation and pitch. Start with one 5-second clip by setting both duration fields to 5. Even a short export analyses the ride.
4. Choose **Melhores** for repeatable local results, **Variados** for variety or **Inéditos** to exclude previously used intervals. Use **Prioridades** to adjust event ranking. **Marcar momentos** accepts timestamps in minutes and seconds.
5. Leave the OpenAI key blank and traffic analysis off for a local first run with no optional packages. Click **Gerar vídeos**.

Each run exports 1–30 H.264 MP4 clips, 5–60 seconds each, at 1080 × 1920 and 30 fps with audio when available. Equal duration limits give fixed-length clips. Review the results before sharing. MotoCut does not publish them.

## Optional traffic analysis

Run **Instalar transito.cmd** once from the checkout with internet access. This installs NumPy 2.2.6 and OpenCV Headless 4.11.0.86 into extras/ and downloads the [NanoDet model from OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/object_detection_nanodet). The installer checks the SHA-256 digest before writing traffic.onnx. Restart MotoCut and enable **Trânsito**. Inference runs locally on the CPU.

The detector tracks vehicles and estimates relative motion. It cannot reliably identify police or accidents. A camera turn may look like a vehicle moving sideways. Dashboard readings are optical estimates, not GPS measurements. A rapid speed drop does not establish braking.

## Data and privacy

- With the key field empty, video analysis is local. Entering an OpenAI API key enables paid comparison of reduced image sequences from shortlisted candidates. Those images go to OpenAI and may contain identifiable people, plates or locations. Only enable this for material you are authorised to send. The app does not save the key.
- The output folder may contain pistas.json and per-export projeto.json files. These can reveal source paths, timestamps, manual marks and estimated speeds. Keep them private.
- Preferences are in %LOCALAPPDATA%\MotoCut-GSR600.json. History and analysis caches are in %LOCALAPPDATA%\MotoCut\historico. **Limpar histórico** allows clips to be reused while retaining analysis caches.
- Keep recordings, SDKs, exports, logs, local settings, credentials and installed dependencies outside version control. The repository uses a file allowlist. Check staged changes before every commit.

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
py -3.12 MotoCut.pyw
```

The entry point is MotoCut.pyw. interface.py manages Tkinter and background jobs. engine.py coordinates probing, selection, caching and export. selection.py and peaks.py score and schedule highlights. dashboard.py, traffic.py and framing.py handle specialised analysis and transitions.

## Third-party materials

Inter fonts are bundled under the [SIL Open Font License](Inter-OFL.txt). The optional NanoDet model is distributed separately by OpenCV Zoo under [Apache 2.0](NanoDet-LICENSE.txt). Those licenses apply to their respective components. No separate license for MotoCut source code has been selected.
