#requires -Version 5.1
# Optional helper for MuYu. Build provider listed at https://ffmpeg.org/download.html
# Check the versioned ZIP and its .sha256 together when updating this URL.
$ErrorActionPreference = 'Stop'
$url = 'https://www.gyan.dev/ffmpeg/builds/packages/ffmpeg-9.1-essentials_build.zip'
$expected = 'b9bbbb3acece000cbeec994f856649354e52c773807841e78908374b24d658fd'
$tools = [IO.Path]::Combine($PSScriptRoot, 'tools')
$target = [IO.Path]::Combine($tools, 'ffmpeg')
$names = @('ffmpeg.exe', 'ffprobe.exe')

function Install-MuYuVideoTools {
    if (-not [Environment]::Is64BitOperatingSystem) { throw '这个压缩包适用于 64 位 Windows。' }
    foreach ($path in @($tools, $target)) {
        if ([IO.File]::Exists($path)) { throw "目录位置已有同名文件 $path" }
        if ([IO.Directory]::Exists($path) -and
            ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint)) {
            throw "安装目录为链接，请手动配置 $path"
        }
    }
    $present = @($names | Where-Object { [IO.File]::Exists([IO.Path]::Combine($target, $_)) })
    if ($present.Count -eq 2) {
        Write-Host "已有两个视频工具，未下载或替换文件。重启幕语后即可使用。"
        Write-Host $target
        return
    }
    if ($present.Count -ne 0) { throw "目录中已有 $present，请手动补齐另一项。已有文件不会被覆盖。" }

    Write-Host '幕语 MuYu  |  视频工具'
    Write-Host '从 Gyan 下载 FFmpeg 9.1 Windows x64 Essentials 压缩包，约 114 MiB。'
    Write-Host $url
    Write-Host '核对 SHA-256 后，仅提取 ffmpeg.exe 和 ffprobe.exe 到以下目录。'
    Write-Host $target
    Write-Host '不会上传视频、运行下载的程序或修改系统设置。若已配置系统 PATH，可跳过。'
    $answer = Read-Host '确认下载请输入 Y，直接回车取消'
    if ($answer -ne 'Y') { Write-Host '已取消。'; return }

    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $null = [IO.Directory]::CreateDirectory($tools)
    $stage = [IO.Path]::Combine($tools, 'muyu-download-' + [Guid]::NewGuid().ToString('N'))
    $zip = [IO.Path]::Combine($stage, 'tools.zip')
    $null = [IO.Directory]::CreateDirectory($stage)
    try {
        Write-Host '正在下载，请稍候…'
        $ProgressPreference = 'SilentlyContinue'
        Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile $zip -MaximumRedirection 0 -TimeoutSec 600
        $stream = [IO.File]::OpenRead($zip)
        try {
            $actual = (Get-FileHash -InputStream $stream -Algorithm SHA256).Hash
            if ($actual -ne $expected) { throw '下载文件的 SHA-256 校验失败，已中止，未提取程序。' }
            Write-Host '校验通过，正在提取两个视频工具…'
            $stream.Position = 0
            $archive = [IO.Compression.ZipArchive]::new($stream, [IO.Compression.ZipArchiveMode]::Read)
            try {
                foreach ($name in $names) {
                    $entry = $archive.GetEntry("ffmpeg-9.1-essentials_build/bin/$name")
                    if (-not $entry -or -not $entry.Length) { throw "压缩包中未找到 $name。" }
                    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, [IO.Path]::Combine($stage, $name), $false)
                }
            } finally { $archive.Dispose() }
        } finally { $stream.Dispose() }
        $null = [IO.Directory]::CreateDirectory($target)
        foreach ($name in $names) {
            [IO.File]::Move([IO.Path]::Combine($stage, $name), [IO.Path]::Combine($target, $name))
        }
        Write-Host '视频工具已就绪。请退出并重新打开幕语。'
    } finally {
        # Only remove known scratch files. Never delete or replace existing tools.
        try {
            foreach ($name in @('tools.zip') + $names) {
                [IO.File]::Delete([IO.Path]::Combine($stage, $name))
            }
            [IO.Directory]::Delete($stage, $false)
        } catch { Write-Warning "临时目录未清理完毕 $stage" }
    }
}

try {
    Install-MuYuVideoTools
} catch {
    Write-Host ('未能完成配置。' + $_.Exception.Message) -ForegroundColor Yellow
    Write-Host '也可手动下载并核对 ZIP，再将 bin 中的 ffmpeg.exe 和 ffprobe.exe 放到以下目录，重启幕语。'
    Write-Host $target
    Write-Host $url
    Write-Host "SHA-256  $expected"
    exit 1
}
