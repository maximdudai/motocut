# Run from the checkout with x64 MSVC, Windows SDK, CMake 3.31 and Ninja on PATH.
# Local build only. Use an extracted OpenCV 4.11.0 source tree.
param([Parameter(Mandatory)][string]$Source, [string]$Output='.build/opencv-no-ipp')
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
Set-Location $root
$src=(Resolve-Path $Source).Path
$folder=(New-Item -ItemType Directory -Force $Output).FullName
if (Test-Path "$folder/CMakeCache.txt") { throw 'Use an empty build folder' }
$env:PYTHONPATH="$root/extras"
$py=(python -c "import sys; assert sys.version_info[:2]==(3,12);print(sys.base_prefix)").Replace('\','/')
$np=(python -c "import numpy; assert numpy.__version__=='2.2.6';print(numpy.get_include())").Replace('\','/')
Push-Location $folder
try {
    cmake -S "$src" -B . -DCMAKE_TRY_COMPILE_CONFIGURATION=Release -DCMAKE_CXX_FLAGS_DEBUG=/Z7 -DCMAKE_C_FLAGS_DEBUG=/Z7 -G Ninja -DCMAKE_BUILD_TYPE=Release `
        "-DBUILD_LIST=core,imgproc,dnn,python3" -DBUILD_SHARED_LIBS=OFF -DBUILD_WITH_STATIC_CRT=OFF `
        -DBUILD_TESTS=OFF -DBUILD_PERF_TESTS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_opencv_apps=OFF `
        -DWITH_IPP=OFF -DWITH_ITT=OFF -DWITH_OPENCL=OFF -DWITH_MSMF=OFF -DWITH_FFMPEG=OFF -DWITH_ADE=OFF `
        -DWITH_LAPACK=OFF -DWITH_OPENEXR=OFF -DWITH_OPENJPEG=OFF -DWITH_JPEG=OFF -DWITH_TIFF=OFF `
        -DWITH_PNG=OFF -DWITH_WEBP=OFF -DWITH_DIRECTX=OFF `
        "-DCPU_DISPATCH=SSE4_1,SSE4_2,AVX,FP16,AVX2" `
        -DPYTHON3_EXECUTABLE="$py/python.exe" -DPYTHON3_INCLUDE_DIR="$py/include" `
        -DPYTHON3_LIBRARY="$py/libs/python312.lib" -DPYTHON3_NUMPY_INCLUDE_DIRS="$np" `
        -DOPENCV_SKIP_PYTHON_LOADER=ON -DOPENCV_DNN_OPENCL=OFF -DENABLE_PYLINT=OFF `
        -DENABLE_FLAKE8=OFF -DBUILD_JAVA=OFF -DWITH_PROTOBUF=ON -DBUILD_PROTOBUF=ON -DCMAKE_C_COMPILER=cl -DCMAKE_CXX_COMPILER=cl
    if ($LASTEXITCODE) { throw 'CMake configuration failed' }
    if (!(Select-String -Quiet -Path CMakeCache.txt -Pattern '^WITH_IPP:BOOL=OFF$')) { throw 'IPP configuration error' }
    ninja -j 4 opencv_python3
    if ($LASTEXITCODE) { throw 'Compilation failed' }
    Get-FileHash lib/python3/*.pyd
} finally {
    Pop-Location
}
