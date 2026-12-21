# Run only on the disposable GitHub-hosted Windows runner. No elevation, global
# setting changes or notification/permission dialogs are automated here.
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or
    $env:RUNNER_OS -ne 'Windows' -or $env:GITHUB_REPOSITORY -ne 'EasyLinkLabs/EasyLink-Docs' -or
    $env:GITHUB_REF -ne 'refs/heads/main') {
    throw 'Requires the hosted EasyLink-Docs main workflow'
}

function Report([string]$Text) {
    Write-Host "PASS $Text"
    "- PASS $Text" >> $env:GITHUB_STEP_SUMMARY
}

$release = Get-Content -LiteralPath "$env:RUNNER_TEMP/latest.json" -Raw | ConvertFrom-Json
$tag = $release.tag_name
$name = 'EasyLink-Setup-x64.exe'
if ($release.draft -or $release.prerelease -or $tag -cnotmatch '^build-[0-9]+$') {
    throw 'Unexpected public release'
}
$assets = @($release.assets | Where-Object { $_.name -ceq $name -and $_.state -eq 'uploaded' })
if ($assets.Count -ne 1 -or $assets[0].digest -cnotmatch '^sha256:[a-f0-9]{64}$') {
    throw 'Missing or ambiguous Windows release digest'
}
$url = "https://github.com/EasyLinkLabs/EasyLink/releases/download/$tag/$name"
if ($assets[0].browser_download_url -cne $url) { throw 'Unexpected installer URL' }
$root = Join-Path $env:RUNNER_TEMP ("EasyLinkTest-" + [guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $root
$setup = Join-Path $root $name
$dir = Join-Path $root 'install'
$exe = Join-Path $dir 'easylink.exe'
$uninstaller = Join-Path $dir 'unins000.exe'
Invoke-WebRequest -Uri $url -OutFile $setup -TimeoutSec 120 -MaximumRetryCount 2
$digest = (Get-FileHash -LiteralPath $setup -Algorithm SHA256).Hash.ToLowerInvariant()
if ("sha256:$digest" -cne $assets[0].digest -or (Get-Item -LiteralPath $setup).Length -ne $assets[0].size) {
    throw 'Public installer digest or size mismatch'
}
Report "$tag · $name · SHA-256 $digest"

# Refuse any existing per-user installation or matching shortcuts. Inno Setup
# must never redirect an update to a previously registered directory.
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\EasyLinkLabs.EasyLink_is1'
if (Test-Path -LiteralPath $key) { throw 'Found an existing installation' }
foreach ($folder in 'Programs','DesktopDirectory') {
    $link = Join-Path ([Environment]::GetFolderPath($folder)) 'EasyLink.lnk'
    if (Test-Path -LiteralPath $link) { throw 'Found an existing shortcut' }
}

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class EasyLinkWindow {
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint process);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr hwnd);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)]
  static extern int GetClassName(IntPtr hwnd, StringBuilder name, int length);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)]
  static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, UIntPtr w, IntPtr l,
                                          uint flags, uint timeout, out UIntPtr result);
  [DllImport("user32.dll", CharSet = CharSet.Unicode)]
  static extern bool PostMessage(IntPtr hwnd, uint msg, UIntPtr w, IntPtr l);

  public static bool Matches(IntPtr hwnd, uint process) {
    uint owner;
    var name = new StringBuilder(80);
    return hwnd != IntPtr.Zero && GetWindowThreadProcessId(hwnd, out owner) != 0
      && owner == process && IsWindowVisible(hwnd)
      && GetClassName(hwnd, name, name.Capacity) > 0
      && name.ToString() == "FLUTTER_RUNNER_WIN32_WINDOW";
  }

  public static bool Responds(IntPtr hwnd, uint process) {
    UIntPtr result;
    // WM_NULL with SMTO_ABORTIFHUNG | SMTO_ERRORONEXIT.
    return Matches(hwnd, process) && SendMessageTimeout(hwnd, 0, UIntPtr.Zero,
      IntPtr.Zero, 0x22, 3000, out result) != IntPtr.Zero;
  }

  public static bool Close(IntPtr hwnd, uint process) {
    return Matches(hwnd, process) && PostMessage(hwnd, 0x0010, UIntPtr.Zero, IntPtr.Zero);
  }
}
'@

# Check metadata only. Do not read the vault, the profile or any personal files.
$support = Join-Path ([Environment]::GetFolderPath('ApplicationData')) 'EasyLinkLabs\EasyLink'
$vault = Join-Path $support 'flutter_secure_storage.dat'
$display = Join-Path $support 'device-display-v1.json'
if ((Test-Path -LiteralPath $vault) -or (Test-Path -LiteralPath $display)) {
    throw 'The clean runner already has EasyLink profile data'
}
$script:initialStamp = $null

function Test-ProfileMetadata {
    $timeout = [DateTime]::UtcNow.AddSeconds(35)
    do {
        $secure = Get-Item -LiteralPath $vault -ErrorAction SilentlyContinue
        $settings = Get-Item -LiteralPath $display -ErrorAction SilentlyContinue
        if ($secure -and $secure.Length -gt 0 -and $settings -and $settings.Length -gt 0) {
            $stamp = "$($secure.LastWriteTimeUtc.Ticks)/$($secure.Length)/$($settings.LastWriteTimeUtc.Ticks)/$($settings.Length)"
            if ($null -eq $script:initialStamp) {
                $script:initialStamp = $stamp
                Report 'First launch created a nonempty protected store and display settings'
            } elseif ($stamp -cne $script:initialStamp) {
                throw 'Settings or the protected store were rewritten on the second launch'
            } else {
                Report 'Profile file lengths and modification times survived reinstall and relaunch'
            }
            return
        }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $timeout)
    throw 'Expected application settings and protected store were not created'
}

function Test-InstalledMedia([string]$Phase) {
    # Inspect only the files installed in the isolated test directory. Never
    # register the optional component or install any audio endpoints here.
    $unexpected = Get-ChildItem -LiteralPath $dir -Recurse -Force -File | Where-Object {
        $_.Extension -in '.sys','.inf','.cat','.cab','.msi','.zip' -or
        $_.Name -match 'VB-?CABLE' -or
        ($_.Extension -eq '.exe' -and $_.Name -notin 'easylink.exe','EasyLinkCameraSetup.exe','unins000.exe')
    }
    if ($unexpected) { throw 'Unexpected driver, archive or installer in release' }
    # Log a digest for comparison with the installed DLL exercised in CI,
    # then check that the same bytes survive a reinstall.
    $bridge = Join-Path $dir 'flutter_webrtc_plugin.dll'
    $bridgeHash = (Get-FileHash -LiteralPath $bridge -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($script:initialBridgeHash -and $script:initialBridgeHash -cne $bridgeHash) {
        throw 'The WebRTC plugin changed on a same-version reinstall'
    }
    $script:initialBridgeHash = $bridgeHash
    $component = Get-Item -LiteralPath (Join-Path $dir 'EasyLinkCameraSetup.exe')
    $cameraHash = (Get-FileHash -LiteralPath $component.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    $runner = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($exe))
    if (!$runner.Contains($cameraHash)) { throw 'Embedded camera installer digest mismatch' }
    Report "$Phase · installed WebRTC plugin SHA-256 $bridgeHash"
    Report "$Phase · verified package contents · camera setup $($component.Length) bytes SHA-256 $cameraHash"
}

function Test-Launch([string]$Phase) {
    foreach ($file in 'easylink.exe','easylink_core.dll','flutter_windows.dll','libwebrtc.dll',
                         'flutter_webrtc_plugin.dll','flutter_secure_storage_windows_plugin.dll','data/app.so','unins000.exe') {
        if (!(Test-Path -LiteralPath (Join-Path $dir $file) -PathType Leaf)) {
            throw "Missing installed file $file"
        }
    }
    # The fourth Windows FILEVERSION field comes from flutter --build-number.
    # Ensure the actual installed runner matches the public release on both passes.
    $version = (Get-Item -LiteralPath $exe).VersionInfo
    if ($version.FilePrivatePart -ne [int]$tag.Substring(6)) {
        throw "Installed runner build $($version.FilePrivatePart) does not match $tag"
    }
    Report "$Phase · installed runner $($version.FileVersion) matches $tag"
    Test-InstalledMedia $Phase
    $app = Start-Process -FilePath $exe -WorkingDirectory $dir -PassThru
    try {
        $deadline = [DateTime]::UtcNow.AddSeconds(60)
        do {
            Start-Sleep -Milliseconds 300
            $app.Refresh()
            if ($app.HasExited) { throw "Early exit from EasyLink: $($app.ExitCode)" }
            $window = $app.MainWindowHandle
            $ready = $app.MainWindowTitle -ceq 'EasyLink' -and
                [EasyLinkWindow]::Matches($window, $app.Id)
        } until ($ready -or [DateTime]::UtcNow -ge $deadline)
        if (!$ready -or $app.Path -ne $exe) { throw 'Expected EasyLink window did not appear' }
        foreach ($probe in 1,2) {
            Start-Sleep -Milliseconds 900
            if ($app.HasExited -or ![EasyLinkWindow]::Responds($window, $app.Id)) {
                throw "EasyLink stopped responding on probe $probe"
            }
        }
        Test-ProfileMetadata
        Report "$Phase · visible EasyLink window and two successful WM_NULL replies"
        if (![EasyLinkWindow]::Close($window, $app.Id) -or !$app.WaitForExit(20000) -or $app.ExitCode -ne 0) {
            throw 'WM_CLOSE did not produce a clean exit'
        }
        Report "$Phase · closed via WM_CLOSE, exit 0"
    } finally {
        # Failure recovery is restricted to the exact process handle we launched.
        if (!$app.HasExited -and $app.Path -eq $exe) {
            $app.Kill()
            $null = $app.WaitForExit(10000)
        }
        $app.Dispose()
    }
}

$flags = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /NOCLOSEAPPLICATIONS /NORESTARTAPPLICATIONS'
$script:initialBridgeHash = $null
try {
    foreach ($phase in 'Fresh installation','Same-version in-place reinstall') {
        $install = Start-Process -FilePath $setup -ArgumentList "$flags /SP- /DIR=`"$dir`"" -PassThru -Wait
        if ($install.ExitCode -ne 0) { throw "Setup returned $($install.ExitCode)" }
        Test-Launch $phase
    }
} finally {
    if (Test-Path -LiteralPath $uninstaller -PathType Leaf) {
        $uninstall = Start-Process -FilePath $uninstaller -ArgumentList $flags -PassThru -Wait
        if ($uninstall.ExitCode -ne 0) { throw "Uninstaller returned $($uninstall.ExitCode)" }
    }
}
# Do not remove anything manually. Check the uninstaller's own result.
$deadline = [DateTime]::UtcNow.AddSeconds(20)
while ((Test-Path -LiteralPath $dir) -and [DateTime]::UtcNow -lt $deadline) {
    Start-Sleep -Milliseconds 300
}
if ((Test-Path -LiteralPath $dir) -and (Get-ChildItem -LiteralPath $dir -Force)) {
    throw 'Uninstaller left files in the isolated installation directory'
}
if (Test-Path -LiteralPath $key) { throw 'Uninstaller left its product registration' }
Report 'Uninstalled · no files in the isolated installation directory or product registration'
