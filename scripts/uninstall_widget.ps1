# 업무 위젯 삭제 — 터미널 없이 확인 창으로 진행한다 (위젯_삭제.cmd 가 부른다)
function Export-WidgetNotes {
  param([string]$StateFile, [string]$BackupFolder)
  $ErrorActionPreference = "Stop"
  # Windows PowerShell 5.1에서도 빈 배열과 한 항목짜리 배열을 보존한다.
  Add-Type -AssemblyName System.Web.Extensions
  $json = New-Object System.Web.Script.Serialization.JavaScriptSerializer
  $json.MaxJsonLength = [int]::MaxValue
  $utf8 = [Text.UTF8Encoding]::new($false, $true)
  $state = $json.DeserializeObject([IO.File]::ReadAllText($StateFile, $utf8))
  if ($state -isnot [Collections.IDictionary]) { throw "상태 파일 형식 오류" }
  $notes = @{}
  foreach ($key in @("memo", "memos", "events")) {
    if ($state.ContainsKey($key)) {
      if ($key -ne "memo" -and $state[$key] -isnot [Array]) { throw "목록 형식 오류" }
      $notes[$key] = $state[$key]
    }
  }
  $content = $json.Serialize($notes)
  [void][IO.Directory]::CreateDirectory($BackupFolder)
  $file = Join-Path $BackupFolder ("notes-" + (Get-Date -Format "yyyyMMdd-HHmmss-fffffff") + ".json")
  $stream = [IO.File]::Open($file, "CreateNew", "Write", "None")
  try {
    $bytes = $utf8.GetBytes($content)
    $stream.Write($bytes, 0, $bytes.Length)
    $stream.Flush($true)
  } finally { $stream.Dispose() }
  $saved = [IO.File]::ReadAllText($file, $utf8)
  if ($saved -cne $content) { throw "백업 내용 확인 실패" }
  $check = $json.DeserializeObject($saved)
  foreach ($key in $notes.Keys) {
    if (!$check.ContainsKey($key) -or $json.Serialize($check[$key]) -cne $json.Serialize($notes[$key])) {
      throw "백업 항목 확인 실패"
    }
  }
  return $file
}

function Test-WidgetRunning {
  $handle = $null
  if ([Threading.Mutex]::TryOpenExisting("neis-edufine-widget", [ref]$handle)) {
    $handle.Dispose()
    return $true
  }
  return $false
}

Add-Type -AssemblyName System.Windows.Forms
$kit = Join-Path $env:LOCALAPPDATA "neis-automation-kit"
$cfg = Join-Path $env:LOCALAPPDATA "neis-automation"
$msg = "업무 위젯을 이 컴퓨터에서 지웁니다.`n`n지워지는 것`n · 메모·체크리스트·알림·달력 일정 (다음 단계에서 백업 선택 가능)`n · 일별 자동 백업·복원 전 자료 (필요하면 설정에서 먼저 내보내세요)`n · 위젯·설치된 도구 폴더`n · 바탕화면·시작프로그램의 «업무위젯»`n · 저장해 둔 인증서 설정과 인증서 암호 (Windows 자격 증명 관리자)`n · 위젯용 크롬 로그인 기록`n`n안 지워지는 것`n · 평소 쓰는 크롬, 인증서 파일, 파이썬`n`n지울까요?"
$r = [Windows.Forms.MessageBox]::Show($msg, "업무 위젯 삭제", "YesNo", "Question", "Button2")
if ($r -ne "Yes") { exit 0 }
$log = @()
$backupInfo = ""
$stateFile = Join-Path $cfg "widget_state.json"
$backupFolder = Join-Path $env:LOCALAPPDATA "work-widget-backups"
try {
  if (Test-WidgetRunning) { throw "위젯에서 ‘위젯 완전 종료’를 선택한 뒤 다시 실행하세요." }
  if (Test-Path -LiteralPath $stateFile -ErrorAction Stop) {
    $choice = [Windows.Forms.MessageBox]::Show("메모와 달력 일정을 백업할까요?`n`n예 — 아래 폴더에 일반 JSON 파일로 저장한 뒤 삭제`n$backupFolder`n아니요 — 백업 없이 모두 삭제`n취소 — 삭제 중단`n`n백업에는 메모 내용이 포함됩니다. 파일을 안전하게 관리해 주세요.", "업무 위젯 자료 보존", "YesNoCancel", "Question", "Button1")
    if ($choice -eq "Cancel") { exit 0 }
    if ($choice -eq "Yes") {
      try { $backup = Export-WidgetNotes $stateFile $backupFolder }
      catch { throw "메모·일정 백업을 확인할 수 없어 원본을 그대로 두었습니다." }
      $backupInfo = "`n`n메모·일정 백업`n$backup"
    } elseif ([Windows.Forms.MessageBox]::Show("백업 없이 메모와 일정을 영구 삭제할까요?", "삭제 확인", "YesNo", "Warning", "Button2") -ne "Yes") {
      exit 0
    }
  }
  if (Test-WidgetRunning) { throw "위젯이 다시 켜졌습니다. 완전히 종료한 다음 다시 실행하세요." }
} catch {
  [Windows.Forms.MessageBox]::Show("삭제하지 않았습니다.`n$($_.Exception.Message)$backupInfo", "업무 위젯 삭제", "OK", "Warning") | Out-Null
  exit 1
}
try {
  # 위젯은 이미 정상 종료했다. 전용 브라우저만 닫는다.
  Get-CimInstance Win32_Process | Where-Object {
    $_.Name -in @("chrome.exe", "msedge.exe") -and $_.CommandLine -like "*neis-automation\chrome_profile*"
  } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  Start-Sleep 2
  # 2) 바로가기 — 이 위젯을 가리키는 것만
  $sh = New-Object -ComObject WScript.Shell
  $dirs = @([Environment]::GetFolderPath("Desktop"), [Environment]::GetFolderPath("Startup"), [Environment]::GetFolderPath("CommonDesktopDirectory"))
  foreach ($d in $dirs) {
    foreach ($nm in @("업무위젯.lnk", "나이스 에듀파인 바로가기.lnk")) {
      $l = Join-Path $d $nm
      if (Test-Path $l) {
        $s = $sh.CreateShortcut($l)
        if ("$($s.Arguments) $($s.TargetPath)" -like "*neis-automation-kit*") { Remove-Item $l -Force -ErrorAction SilentlyContinue; $log += "바로가기 삭제" }
      }
    }
  }
  # 3) 저장된 인증서 암호 (keyring 서비스 이름 neis-automation)
  cmdkey /list 2>$null | Select-String "Target:\s*(.*neis-automation.*)$" | ForEach-Object {
    $t = $_.Matches[0].Groups[1].Value.Trim(); cmdkey /delete:"$t" | Out-Null; $log += "암호 삭제"
  }
  # 4) 폴더
  Remove-Item "$kit-update-pending.json" -Force -ErrorAction SilentlyContinue
  foreach ($p in @($kit, $cfg, "$kit-update-backup")) { if (Test-Path $p) { Remove-Item $p -Recurse -Force -ErrorAction Stop; $log += "폴더 삭제" } }
  [Windows.Forms.MessageBox]::Show("지웠습니다.`n(설치 묶음을 풀어 둔 폴더는 직접 지우셔도 됩니다)$backupInfo", "업무 위젯 삭제", "OK", "Information") | Out-Null
} catch {
  [Windows.Forms.MessageBox]::Show("일부를 지우지 못했습니다. 컴퓨터를 다시 켠 뒤 한 번 더 실행해 보세요.`n`n$($_.Exception.Message)$backupInfo", "업무 위젯 삭제", "OK", "Warning") | Out-Null
}
