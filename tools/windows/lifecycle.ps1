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

$release = Get-Content -LiteralPath "$env:RUNNER_TEMP/release.json" -Raw | ConvertFrom-Json
$tag = $release.tag_name
$name = 'EasyLink-Setup-x64.exe'
if ($release.draft -or $release.prerelease -ne [bool]$env:PREVIEW_TAG) { throw 'Unexpected release channel' }
$releaseVersion = ''
if ($env:PREVIEW_TAG) {
    if ($tag -cne $env:PREVIEW_TAG -or
        $tag -cnotmatch '^windows-v([0-9]+\.[0-9]+\.[0-9]+)-preview\.([1-9][0-9]*)\z') {
        throw 'Unexpected Windows prerelease'
    }
    $releaseVersion = $Matches[1]
    $label = "EasyLink Windows v$releaseVersion 测试版 $($Matches[2]) · build-"
    if ($release.name -cnotmatch ('^' + [regex]::Escape($label) + '([1-9][0-9]*)\z')) {
        throw 'Unexpected prerelease title'
    }
    $build = [int]$Matches[1]
} elseif ($tag -cmatch '^build-([1-9][0-9]*)$') {
    $build = [int]$Matches[1]
} elseif ($tag -cmatch '^v([0-9]+\.[0-9]+\.[0-9]+)$') {
    $releaseVersion = $Matches[1]
    $title = '^EasyLink ' + [regex]::Escape($tag) + ' 测试版 · build-([1-9][0-9]*)$'
    if ($release.name -cnotmatch $title) { throw 'Unexpected release title' }
    $build = [int]$Matches[1]
} else {
    throw 'Unexpected release tag'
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
Report "$tag · build-$build · $name · SHA-256 $digest"

# Freeze the last v0.7 Windows installer by its published SHA-256. Do not
# follow links in a release body or execute a replaced historical asset.
$baseline = Join-Path $root 'EasyLink-Setup-build-15.exe'
if ($build -gt 15) {
    $baselineUrl = "https://github.com/EasyLinkLabs/EasyLink/releases/download/build-15/$name"
    Invoke-WebRequest -Uri $baselineUrl -OutFile $baseline -TimeoutSec 120 -MaximumRetryCount 2
    $baselineHash = (Get-FileHash -LiteralPath $baseline -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($baselineHash -cne '209d07690784f26777ea1a8205df62c8ff00a560c9447498cc7fdb832001fb07') {
        throw 'Historical build-15 installer digest mismatch'
    }
    Report "build-15 · pinned upgrade baseline SHA-256 $baselineHash"
}

# Refuse any existing per-user installation or matching shortcuts. Inno Setup
# must never redirect an update to a previously registered directory.
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\EasyLinkLabs.EasyLink_is1'
if (Test-Path -LiteralPath $key) { throw 'Found an existing installation' }
$meetingLink = Join-Path ([Environment]::GetFolderPath('Programs')) 'EasyLink Meeting Setup.lnk'
if (Test-Path -LiteralPath $meetingLink) { throw 'Found an existing meeting shortcut' }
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
                throw 'Settings or the protected store were rewritten after installation'
            } else {
                Report 'Profile file lengths and modification times survived install and relaunch'
            }
            return
        }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $timeout)
    throw 'Expected application settings and protected store were not created'
}

function Test-NoComponent {
    foreach ($path in 'HKLM:\SOFTWARE\Classes\CLSID\{EDB2BB1A-6B42-4EAB-9F85-2A89C8B2E38F}',
                      'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\EasyLinkLabs.EasyLinkCamera_is1',
                      (Join-Path $env:ProgramFiles 'EasyLink\Camera')) {
        if (Test-Path -LiteralPath $path) { throw "Unexpected system camera component at $path" }
    }
}

function Test-InstalledMedia([string]$Phase) {
    Test-NoComponent
    $location = (Get-ItemPropertyValue -LiteralPath $key -Name InstallLocation).TrimEnd('\')
    if ($location -ne $dir) { throw 'The per-user installation location changed' }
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

function Test-Launch([string]$Phase, [int]$ExpectedBuild, [string]$ExpectedVersion) {
    foreach ($file in 'easylink.exe','easylink_core.dll','flutter_windows.dll','libwebrtc.dll',
                         'flutter_webrtc_plugin.dll','flutter_secure_storage_windows_plugin.dll','data/app.so','unins000.exe') {
        if (!(Test-Path -LiteralPath (Join-Path $dir $file) -PathType Leaf)) {
            throw "Missing installed file $file"
        }
    }
    # The fourth Windows FILEVERSION field comes from flutter --build-number.
    $version = (Get-Item -LiteralPath $exe).VersionInfo
    $semantic = "$($version.FileMajorPart).$($version.FileMinorPart).$($version.FileBuildPart)"
    if ($version.FilePrivatePart -ne $ExpectedBuild -or
        ($ExpectedVersion -and $semantic -cne $ExpectedVersion)) {
        throw "Installed runner $semantic build-$($version.FilePrivatePart) does not match $ExpectedVersion build-$ExpectedBuild"
    }
    Report "$Phase · verified installed runner $semantic build-$ExpectedBuild"
    Test-InstalledMedia $Phase
    $arguments = @{}
    if ([version]$semantic -ge [version]'0.8.1') {
        if (!(Test-Path -LiteralPath $meetingLink -PathType Leaf)) { throw 'Missing meeting shortcut' }
        $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($meetingLink)
        if ($shortcut.TargetPath -ne $exe -or $shortcut.Arguments -cne '--meeting-setup') {
            throw 'Unexpected meeting shortcut target'
        }
        $arguments.ArgumentList = '--meeting-setup'
        Report "$Phase · verified meeting setup shortcut target and arguments"
    }
    $app = Start-Process -FilePath $exe -WorkingDirectory $dir -PassThru @arguments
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
function Install-Client([string]$Package, [string]$Extra) {
    $install = Start-Process -FilePath $Package -ArgumentList "$flags /SP- $Extra" -PassThru -Wait
    if ($install.ExitCode -ne 0) { throw "Setup returned $($install.ExitCode)" }
}

$script:initialBridgeHash = $null
Test-NoComponent
try {
    # Only the first installation gets /DIR. On update the installer must
    # recover its previous non-default location, even across languages.
    if ($build -gt 15) {
        Install-Client $baseline "/DIR=`"$dir`""
        Test-Launch 'Fresh installation of build-15' 15 '0.7.0'
        $script:initialBridgeHash = $null
        Install-Client $setup '/LANG=zhCN'
        Test-Launch "In-place upgrade from build-15 to $tag" $build $releaseVersion
    } else {
        Install-Client $setup "/DIR=`"$dir`""
        Test-Launch 'Fresh installation' $build $releaseVersion
    }
    Install-Client $setup '/LANG=en'
    Test-Launch 'Same-version in-place reinstall' $build $releaseVersion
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
if (Test-Path -LiteralPath $meetingLink) { throw 'Uninstaller left meeting shortcut' }
Test-NoComponent
Report 'Uninstalled · no files in the isolated installation directory, product registration or system camera component'
