param(
    [string]$Version = "1.4.0",
    [int]$VersionCode = 10400,
    [string]$OutFile = ""
)

# Сборка APK для планшетов без Gradle: aapt2 -> javac -> d8 -> zipalign -> apksigner.
# Требуется Android SDK (platforms/android-34, build-tools) и JDK 17+.
$ErrorActionPreference = "Stop"

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Split-Path -Parent $Here
if (-not $OutFile) {
    $OutFile = Join-Path $RepoRoot "release\DesktopCat-v$Version.apk"
}

$Sdk = $env:ANDROID_HOME
if (-not $Sdk) { $Sdk = $env:ANDROID_SDK_ROOT }
if (-not $Sdk) { $Sdk = Join-Path $env:LOCALAPPDATA "Android\Sdk" }
if (-not (Test-Path $Sdk)) { throw "Android SDK не найден. Укажите ANDROID_HOME." }

$BuildTools = Get-ChildItem (Join-Path $Sdk "build-tools") -Directory |
    Where-Object { Test-Path (Join-Path $_.FullName "aapt2.exe") } |
    Sort-Object { [version]$_.Name } -Descending | Select-Object -First 1
if (-not $BuildTools) { throw "build-tools с aapt2.exe не найдены в $Sdk\build-tools" }
$BT = $BuildTools.FullName

$PlatformJar = Get-ChildItem (Join-Path $Sdk "platforms") -Directory |
    Where-Object { Test-Path (Join-Path $_.FullName "android.jar") } |
    Sort-Object Name | Select-Object -Last 1 |
    ForEach-Object { Join-Path $_.FullName "android.jar" }
if (-not $PlatformJar) { throw "android.jar не найден в $Sdk\platforms" }

function Find-JdkTool([string]$Name) {
    $exe = "$Name.exe"
    if ($env:JAVA_HOME) {
        $candidate = Join-Path $env:JAVA_HOME "bin\$exe"
        if (Test-Path $candidate) { return $candidate }
    }
    $cmd = Get-Command $exe -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    throw "Не найден $exe (нужен JDK 17+)."
}

$Javac = Find-JdkTool "javac"
$Jar = Find-JdkTool "jar"
$Keytool = Find-JdkTool "keytool"

# aapt2 не открывает пути с кириллицей, поэтому собираем в ASCII-каталоге
# (%LOCALAPPDATA%\DesktopCatAndroid), а готовый APK копируем в release/.
$Work = Join-Path $env:LOCALAPPDATA "DesktopCatAndroid"
$Build = Join-Path $Work "build"
$Src = Join-Path $Work "src"
if (Test-Path $Build) { Remove-Item $Build -Recurse -Force }
if (Test-Path $Src) { Remove-Item $Src -Recurse -Force }
New-Item -ItemType Directory -Force -Path $Src, $Build | Out-Null
Copy-Item (Join-Path $Here "AndroidManifest.xml") $Src -Force
Copy-Item (Join-Path $Here "res") $Src -Recurse -Force
Copy-Item (Join-Path $Here "java") $Src -Recurse -Force

$GenDir = Join-Path $Build "gen"
$ClassesDir = Join-Path $Build "classes"
$DexDir = Join-Path $Build "dex"
New-Item -ItemType Directory -Force -Path $GenDir, $ClassesDir, $DexDir | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $OutFile) | Out-Null

Write-Host "[1/7] Подготовка каталогов: $Src"
Write-Host "[2/7] aapt2 compile res/"
$ResZip = Join-Path $Build "res.zip"
& (Join-Path $BT "aapt2.exe") compile --dir (Join-Path $Src "res") -o $ResZip
if ($LASTEXITCODE -ne 0) { throw "aapt2 compile failed" }

Write-Host "[3/7] aapt2 link"
$BaseApk = Join-Path $Build "base.apk"
& (Join-Path $BT "aapt2.exe") link -o $BaseApk `
    -I $PlatformJar `
    --manifest (Join-Path $Src "AndroidManifest.xml") `
    --java $GenDir `
    --min-sdk-version 24 `
    --target-sdk-version 34 `
    --version-code $VersionCode `
    --version-name $Version `
    $ResZip
if ($LASTEXITCODE -ne 0) { throw "aapt2 link failed" }

Write-Host "[4/7] javac"
$Sources = @()
$Sources += Get-ChildItem $GenDir -Recurse -Filter *.java | ForEach-Object { $_.FullName }
$Sources += Get-ChildItem (Join-Path $Src "java") -Recurse -Filter *.java | ForEach-Object { $_.FullName }
$ArgFile = Join-Path $Build "sources.txt"
($Sources | ForEach-Object { '"' + ($_ -replace '\\', '/') + '"' }) | Set-Content -LiteralPath $ArgFile -Encoding ascii
& $Javac --release 8 -encoding UTF-8 -classpath $PlatformJar -d $ClassesDir "@$ArgFile"
if ($LASTEXITCODE -ne 0) { throw "javac failed" }

Write-Host "[5/7] d8 (dex)"
$ClassesJar = Join-Path $Build "classes.jar"
& $Jar --create --file $ClassesJar -C $ClassesDir .
if ($LASTEXITCODE -ne 0) { throw "jar failed" }
& (Join-Path $BT "d8.bat") --release --min-api 24 --lib $PlatformJar --output $DexDir $ClassesJar
if ($LASTEXITCODE -ne 0) { throw "d8 failed" }

Write-Host "[6/7] упаковка dex"
$Unsigned = Join-Path $Build "unsigned.apk"
& python -c "import shutil, sys, zipfile; shutil.copyfile(sys.argv[1], sys.argv[2]); z = zipfile.ZipFile(sys.argv[2], 'a', zipfile.ZIP_DEFLATED); z.write(sys.argv[3], 'classes.dex'); z.close()" $BaseApk $Unsigned (Join-Path $DexDir "classes.dex")
if ($LASTEXITCODE -ne 0) { throw "dex packaging failed" }

$Aligned = Join-Path $Build "aligned.apk"
& (Join-Path $BT "zipalign.exe") -f -p 4 $Unsigned $Aligned
if ($LASTEXITCODE -ne 0) { throw "zipalign failed" }

Write-Host "[7/7] подпись apksigner"
$Keystore = Join-Path $env:USERPROFILE ".android\desktopcat.keystore"
if (-not (Test-Path $Keystore)) {
    & $Keytool -genkeypair -keystore $Keystore -alias desktopcat -keyalg RSA -keysize 2048 `
        -validity 10000 -storepass desktopcat -keypass desktopcat `
        -dname "CN=DesktopCat, OU=Pet, O=kotikbai-maker, L=Home, C=US"
    if ($LASTEXITCODE -ne 0) { throw "keytool failed" }
}
$SignedApk = Join-Path $Build "DesktopCat-signed.apk"
& (Join-Path $BT "apksigner.bat") sign `
    --ks $Keystore --ks-key-alias desktopcat --ks-pass pass:desktopcat --key-pass pass:desktopcat `
    --out $SignedApk $Aligned
if ($LASTEXITCODE -ne 0) { throw "apksigner sign failed" }
$verifyOut = & (Join-Path $BT "apksigner.bat") verify --print-certs $SignedApk 2>&1
if ($LASTEXITCODE -ne 0) { throw "apksigner verify failed: $verifyOut" }
$verifyOut | Select-Object -First 3

Copy-Item $SignedApk $OutFile -Force
$size = [math]::Round((Get-Item $OutFile).Length / 1KB, 1)
Write-Host "APK собран: $OutFile ($size KB)"
