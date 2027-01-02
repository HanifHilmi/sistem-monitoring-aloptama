# SIMOLA - checks the AWOS's own network from a computer inside it (PRD FR-NET-005, docs/design/awos-network.md).
#
# Once a minute it pings the devices that an Admin ticked in SIMOLA's topology, and sends SIMOLA which of them answered.
#
# What it can do, whatever SIMOLA answers: ping addresses inside ONE network, chosen when it is installed, and send the
# results to ONE address. It takes no commands, signs in nowhere, opens no port and doesn't update itself.
#
# Install, as administrator:   .\awos-network.ps1 -Install -Network <the AWOS network, such as 192.0.2.0/24>
# One round, sends nothing:    .\awos-network.ps1 -Test
# How it is doing:             .\awos-network.ps1 -Status
# Take everything away again:  .\awos-network.ps1 -Remove
#
# For Windows PowerShell 5.1, which is part of Windows. It holds no address and no key: this file is public.

[CmdletBinding(DefaultParameterSetName = 'Status')]
param(
    [Parameter(ParameterSetName = 'Install', Mandatory = $true)][switch]$Install,
    [Parameter(ParameterSetName = 'Install')][string]$Network,
    [Parameter(ParameterSetName = 'Install')][string]$Url = 'https://simola.stamet-rhf.com',
    [Parameter(ParameterSetName = 'Install')][string]$System = 'WIDN-CAT3',
    [Parameter(ParameterSetName = 'Test', Mandatory = $true)][switch]$Test,
    [Parameter(ParameterSetName = 'Status')][switch]$Status,
    [Parameter(ParameterSetName = 'Remove', Mandatory = $true)][switch]$Remove,
    [Parameter(ParameterSetName = 'Run', Mandatory = $true)][switch]$Run
)

Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Version = '1.0'
$TaskName = 'SIMOLA AWOS network'
$ProgramDir = Join-Path $env:ProgramFiles 'SIMOLA AWOS network'
$DataDir = Join-Path $env:ProgramData 'SIMOLA AWOS network'
$ProgramFile = Join-Path $ProgramDir 'awos-network.ps1'
$ConfigFile = Join-Path $DataDir 'config.json'
$DevicesFile = Join-Path $DataDir 'devices.txt'
$WaitingFile = Join-Path $DataDir 'waiting.txt'
$StatusFile = Join-Path $DataDir 'status.txt'
$LogFile = Join-Path $DataDir 'log.txt'
$LockFile = Join-Path $DataDir 'running.lock'
$ClockFile = Join-Path $DataDir 'clock.txt'

$MaxDevices = 60          # more in one list are ignored
$MaxRoundsPerMessage = 60
$KeepRounds = 7 * 24 * 60 # a round a minute, for 7 days without a connection
$SecondOfMinute = 10      # of SIMOLA's minute, so that no round falls on the edge between two
$Utf8 = New-Object System.Text.UTF8Encoding($false)

# ------------------------------------------------------------------------------------------------------ the network
# The three first numbers of a network such as 192.0.2.0/24, with a dot at the end. Only a small private network is
# accepted. All of 172.16 to 172.31 is refused: the station's intranet uses it, and it is off limits.
function Get-NetworkPrefix([string]$Text) {
    if ($Text -notmatch '^([0-9]{1,3})\.([0-9]{1,3})\.([0-9]{1,3})\.0/24\z') {
        throw "'$Text' is not a network such as 10.1.2.0/24."
    }
    $a = [int]$Matches[1]; $b = [int]$Matches[2]; $c = [int]$Matches[3]
    if ($b -gt 255 -or $c -gt 255) { throw "'$Text' is not a network." }
    if (-not ($a -eq 10 -or ($a -eq 192 -and $b -eq 168))) {
        throw "'$Text' is refused: only networks that start with 10. or 192.168. can be checked."
    }
    return "$a.$b.$c."
}

# Whether an address is a device inside that network. Everything else is refused here, whatever SIMOLA says.
function Test-Inside([string]$Address, [string]$Prefix) {
    if (-not $Address.StartsWith($Prefix, [StringComparison]::Ordinal)) { return $false }
    $last = $Address.Substring($Prefix.Length)
    return ($last -match '^[1-9][0-9]{0,2}\z') -and ([int]$last -le 254)
}

# Whether this computer itself has an address in that network. Without one a ping could leave through another network.
function Test-Connected([string]$Prefix) {
    foreach ($card in [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()) {
        if ($card.OperationalStatus -ne [System.Net.NetworkInformation.OperationalStatus]::Up) { continue }
        foreach ($own in $card.GetIPProperties().UnicastAddresses) {
            if (Test-Inside "$($own.Address)" $Prefix) { return $true }
        }
    }
    return $false
}

# ------------------------------------------------------------------------------------------------------ one round
# Pings all addresses at the same time. Gives a table: address -> milliseconds, for those that answered.
function Send-Pings([string[]]$Addresses) {
    $sent = @{}
    $answered = @{}
    try {
        foreach ($address in $Addresses) {
            $ping = New-Object System.Net.NetworkInformation.Ping
            $sent[$address] = @{ Ping = $ping; Task = $null }
            try { $sent[$address].Task = $ping.SendPingAsync($address, 2000) } catch { } # no answer
        }
        $until = [DateTime]::UtcNow.AddSeconds(4)
        foreach ($address in $Addresses) {
            $task = $sent[$address].Task
            if ($null -eq $task) { continue }
            try {
                $left = [int][Math]::Max(1, ($until - [DateTime]::UtcNow).TotalMilliseconds)
                if ($task.Wait($left) -and
                    $task.Result.Status -eq [System.Net.NetworkInformation.IPStatus]::Success) {
                    $answered[$address] = [int]$task.Result.RoundtripTime
                }
            }
            catch { } # no way to it: no answer
        }
    }
    finally { foreach ($one in $sent.Values) { $one.Ping.Dispose() } }
    return $answered
}

# Some devices ignore pings. Windows still knows whether they are there, because it had to ask the network for them
# (ARP). It needs up to about 8 seconds to be sure. Gives a table with those that are there.
function Find-Neighbours([string[]]$Addresses) {
    $there = @{}
    $left = @($Addresses)
    for ($i = 0; $i -lt 10 -and $left.Count -gt 0; $i++) {
        if ($i -gt 0) { Start-Sleep -Seconds 1 }
        $states = @{}
        foreach ($n in @(Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue)) {
            if ($left -contains $n.IPAddress) { $states[$n.IPAddress] += " $($n.State)" }
        }
        $still = @()
        foreach ($address in $left) {
            $state = "$($states[$address])"
            # whole words: "Unreachable" holds "reachable" as well
            if ($state -match '\bReachable\b') { $there[$address] = $true }
            elseif ($state -match '\b(Delay|Probe)\b') { $still += $address }
        }
        $left = $still
    }
    return $there
}

# Checks every device once: one ping; without an answer two more, 5 seconds apart; then whether it is there at all.
# Gives the results as text for SIMOLA, and how many answered.
function Invoke-Round($Devices, [string]$Prefix) {
    $answered = @{}
    $there = @{}
    $silent = @($Devices | ForEach-Object { $_.Address } | Select-Object -Unique)
    if (Test-Connected $Prefix) {
        for ($try = 0; $try -lt 3 -and $silent.Count -gt 0; $try++) {
            if ($try -gt 0) { Start-Sleep -Seconds 3 }
            $new = Send-Pings $silent
            foreach ($address in $new.Keys) { $answered[$address] = $new[$address] }
            $silent = @($silent | Where-Object { -not $answered.ContainsKey($_) })
        }
        if ($silent.Count -gt 0) {
            try { $there = Find-Neighbours $silent }
            catch { Write-Log "Windows could not be asked who is there: $($_.Exception.Message)" }
        }
    }
    $parts = @()
    $up = 0
    $lines = @()
    foreach ($d in $Devices) {
        if ($answered.ContainsKey($d.Address)) {
            $ms = $answered[$d.Address]
            $parts += '{{"id":{0},"up":true,"ms":{1}}}' -f $d.Id, $ms
            $lines += '{0,-28} answers, {1} ms' -f $d.Name, $ms
            $up++
        }
        elseif ($there.ContainsKey($d.Address)) {
            $parts += '{{"id":{0},"up":true}}' -f $d.Id
            $lines += '{0,-28} is there, but ignores pings' -f $d.Name
            $up++
        }
        else {
            $parts += '{{"id":{0},"up":false}}' -f $d.Id
            $lines += '{0,-28} does not answer' -f $d.Name
        }
    }
    return @{ Results = '[' + ($parts -join ',') + ']'; Up = $up; Lines = $lines }
}

# ------------------------------------------------------------------------------------------------------ SIMOLA
# Whether an object from an answer has a field.
function Test-Field($Object, [string]$Name) {
    return ($null -ne $Object) -and ($null -ne $Object.PSObject.Properties[$Name])
}

# The list of devices in an answer, as far as it can be used here. Throws when it isn't a list.
function Read-Devices($Answer, [string]$Prefix) {
    $out = @()
    $refused = 0
    foreach ($d in @($Answer.devices)) {
        if ($null -eq $d) { continue }
        if (-not ((Test-Field $d 'id') -and (Test-Field $d 'addresses')) -or "$($d.id)" -notmatch '^\d{1,9}$') {
            throw 'its list of devices is not one'
        }
        $address = @($d.addresses | Where-Object { Test-Inside "$_" $Prefix }) | Select-Object -First 1
        if (-not $address -or $out.Count -ge $MaxDevices) { $refused++; continue }
        $name = "device $($d.id)"
        if (Test-Field $d 'name') { $name = ("$($d.name)" -replace '[|\x00-\x1f]', ' ').Trim() }
        $out += [pscustomobject]@{ Id = [int]$d.id; Address = "$address"; Name = $name }
    }
    return @{ Devices = $out; Refused = $refused }
}

# Sends rounds (may be none) and gives SIMOLA's answer. The times in it are of this computer's own clock: SIMOLA only
# uses how long ago each round was, so a wrong clock does no harm.
function Send-Message($Config, [long]$Sent, [string[]]$Rounds) {
    $body = '{{"version":"{0}","sent":{1},"rounds":[{2}]}}' -f $Version, $Sent, ($Rounds -join ',')
    $address = '{0}/api/v1/systems/{1}/awos-network' -f $Config.url, $Config.system
    $answer = Invoke-RestMethod -Uri $address -Method Post -Body $body -ContentType 'application/json' `
        -TimeoutSec 20 `
        -Headers @{ Authorization = "Bearer $($Config.key)" } -UserAgent "SIMOLA-AWOS-network/$Version" `
        -MaximumRedirection 0
    # a sign-in page of some network in between also answers, but not like this
    if (-not ((Test-Field $answer 'now') -and (Test-Field $answer 'devices'))) {
        throw 'the answer is not from SIMOLA'
    }
    return $answer
}

# What went wrong: {Status: the number of the HTTP error, or 0 when SIMOLA wasn't reached; Text}.
function Get-Failure($ErrorRecord) {
    $e = $ErrorRecord.Exception
    $status = 0
    if ($e -is [System.Net.WebException] -and $null -ne $e.Response) {
        $status = [int]$e.Response.StatusCode
        $e.Response.Close()
    }
    $text = "SIMOLA answers with error $status"
    if ($status -eq 0) { $text = "no connection with SIMOLA: $($e.Message)" }
    if ($status -eq 401) { $text = 'SIMOLA refuses the key (401): it is wrong, or it was turned off' }
    if ($status -eq 403) { $text = 'SIMOLA refuses this key here (403): it is a key for something else' }
    if ($status -eq 404) { $text = 'SIMOLA does not know this address or system (404)' }
    return @{ Status = $status; Text = $text }
}

# ------------------------------------------------------------------------------------------------------ its files
function Write-Log([string]$Text) {
    try {
        if ((Test-Path $LogFile) -and (Get-Item $LogFile).Length -gt 1MB) {
            Move-Item -Force $LogFile "$LogFile.old"
        }
        $line = '{0:yyyy-MM-dd HH:mm:ss} UTC (this PC)  {1}' -f [DateTime]::UtcNow, $Text
        [System.IO.File]::AppendAllText($LogFile, $line + "`r`n", $Utf8)
    }
    catch { } # a full disk must not stop the checks
}

function Read-Config {
    if (-not (Test-Path $ConfigFile -ErrorAction SilentlyContinue)) {
        throw 'It is not installed here, or this window has no administrator rights.'
    }
    $c = [System.IO.File]::ReadAllText($ConfigFile, $Utf8) | ConvertFrom-Json
    return @{ url = "$($c.url)"; system = "$($c.system)"; network = "$($c.network)"; key = "$($c.key)" }
}

function Read-SavedDevices([string]$Prefix) {
    $out = @()
    if (Test-Path $DevicesFile) {
        foreach ($line in [System.IO.File]::ReadAllLines($DevicesFile, $Utf8)) {
            $p = $line.Split('|')
            if ($p.Count -eq 3 -and $p[0] -match '^\d{1,9}$' -and (Test-Inside $p[1] $Prefix)) {
                $out += [pscustomobject]@{ Id = [int]$p[0]; Address = $p[1]; Name = $p[2] }
            }
        }
    }
    return $out
}

# ------------------------------------------------------------------------------------------------------ the loop
# $S holds everything the program knows while it runs (Start-Checking).

# A clock that only runs forward: what somebody does to the time of this computer doesn't reach it. In milliseconds.
function Get-Now($S) { return [long]($S.Began + $S.Watch.ElapsedMilliseconds) }

# Takes over SIMOLA's time and its list of devices from an answer.
function Use-Answer($S, $Answer) {
    $offset = [long]$Answer.now - (Get-Now $S)
    if (-not $S.Known) {
        # what was measured in this run before SIMOLA was heard has the time of the offset of last time
        foreach ($r in $S.Waiting) { if ($r.Guessed) { $r.Time += $offset - $S.Offset; $r.Guessed = $false } }
        $S.Known = $true
    }
    $S.Offset = $offset
    if ([Math]::Abs($offset - $S.SavedOffset) -gt 1000) {
        [System.IO.File]::WriteAllText($ClockFile, "$offset", $Utf8)
        $S.SavedOffset = $offset
    }
    $read = Read-Devices $Answer $S.Prefix
    $text = @($read.Devices | ForEach-Object { '{0}|{1}|{2}' -f $_.Id, $_.Address, $_.Name }) -join "`r`n"
    $before = @($S.Devices | ForEach-Object { '{0}|{1}|{2}' -f $_.Id, $_.Address, $_.Name }) -join "`r`n"
    if ($text -cne $before) {
        $S.Devices = @($read.Devices)
        [System.IO.File]::WriteAllText($DevicesFile, $text, $Utf8)
        Write-Log "the list changed: $($S.Devices.Count) devices"
    }
    if ($read.Refused -ne $S.Refused) {
        Write-Log "$($read.Refused) devices in the list are outside this network and are not checked"
        $S.Refused = $read.Refused
    }
}

# Sends rounds, or none to hear the time and the list only. Gives $true when they are done with.
function Send-Rounds($S, $Rounds) {
    $sentAt = Get-Now $S
    $offset = $S.Offset
    $texts = @($Rounds | ForEach-Object { '{{"at":{0},"results":{1}}}' -f ($_.Time - $offset), $_.Results })
    try { $answer = Send-Message $S.Config $sentAt $texts }
    catch {
        $failure = Get-Failure $_
        if ($failure.Text -ne $S.Problem) { Write-Log $failure.Text; $S.Problem = $failure.Text }
        # what SIMOLA can't read now it never will: it is dropped, so that the next ones get through
        return [bool](@(400, 413, 422) -contains $failure.Status)
    }
    if ($S.Problem) { Write-Log 'connected again'; $S.Problem = '' }
    $S.LastSent = [DateTime]::UtcNow
    try { Use-Answer $S $answer }
    catch { Write-Log "the answer can't be used: $($_.Exception.Message). The list stays as it was." }
    return $true
}

# A round that couldn't be sent waits in memory, and in a file in case the computer goes off.
function Add-Waiting($S, $Round) {
    $S.Waiting.Add($Round)
    try { [System.IO.File]::AppendAllText($WaitingFile, "$($Round.Time)|$($Round.Results)`r`n", $Utf8) } catch { }
    # after that, a day at a time: the oldest go
    if ($S.Waiting.Count -ge $KeepRounds + 1440) { $S.Waiting.RemoveRange(0, 1440); Save-Waiting $S }
}

# Writes that file anew. A full disk must not stop the checks: then they wait in memory only.
function Save-Waiting($S) {
    $left = @($S.Waiting | ForEach-Object { "$($_.Time)|$($_.Results)" })
    try {
        if ($left.Count -gt 0) { [System.IO.File]::WriteAllLines($WaitingFile, [string[]]$left, $Utf8) }
        elseif (Test-Path $WaitingFile) { Remove-Item -Force $WaitingFile }
    }
    catch { Write-Log "the file of waiting rounds can't be written: $($_.Exception.Message)" }
}

function Read-Waiting {
    $out = New-Object System.Collections.Generic.List[object]
    if (Test-Path $WaitingFile) {
        foreach ($line in @(Get-Content $WaitingFile -Tail $KeepRounds)) {
            $p = "$line".Split('|')
            # a line that was being written when the computer went off is left out
            if ($p.Count -eq 2 -and $p[0] -match '^\d{1,15}$' -and $p[1] -match '^\[\{.*\}\]$') {
                $out.Add(@{ Time = [long]$p[0]; Results = $p[1]; Guessed = $false })
            }
        }
    }
    return , $out
}

# What waited goes after the newest round, the oldest first, at most ten hours of it in one minute.
function Send-Waiting($S) {
    for ($i = 0; $i -lt 10 -and $S.Waiting.Count -gt 0; $i++) {
        $n = [Math]::Min($MaxRoundsPerMessage, $S.Waiting.Count)
        if (-not (Send-Rounds $S ($S.Waiting.GetRange(0, $n).ToArray()))) { break }
        $S.Waiting.RemoveRange(0, $n)
    }
    Save-Waiting $S
    Write-Log "sent what had waited, $($S.Waiting.Count) rounds left"
}

function Save-Status($S, [int]$Up, [int]$Of) {
    $sent = 'never'
    if ($S.LastSent) { $sent = '{0:yyyy-MM-dd HH:mm:ss} UTC' -f $S.LastSent }
    $problem = 'none'
    if ($S.Problem) { $problem = $S.Problem }
    $seconds = [Math]::Round([double]$S.Offset / 1000)
    $clock = "$([Math]::Abs($seconds)) seconds $(if ($seconds -gt 0) { 'behind' } else { 'ahead of' }) SIMOLA's"
    $lines = @(
        ('Last round:        {0:yyyy-MM-dd HH:mm:ss} UTC' -f [DateTime]::UtcNow),
        "Answered:          $Up of $Of devices",
        "Last sent:         $sent",
        "Waiting to go:     $($S.Waiting.Count) rounds",
        "Problem:           $problem",
        "Clock of this PC:  $clock; that does no harm"
    )
    try { [System.IO.File]::WriteAllLines($StatusFile, [string[]]$lines, $Utf8) } catch { }
}

function Start-Checking {
    $config = Read-Config
    # one at a time: Windows starts it again every few minutes in case it stopped
    try { $lock = [System.IO.File]::Open($LockFile, 'OpenOrCreate', 'ReadWrite', 'None') }
    catch { return }
    try {
        $prefix = Get-NetworkPrefix $config.network
        $S = @{
            Config = $config; Prefix = $prefix
            Began = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
            Watch = [System.Diagnostics.Stopwatch]::StartNew()
            # SIMOLA's clock minus this one: as it was last time, until SIMOLA has answered
            Offset = [long]0; SavedOffset = [long]0; Known = $false
            Devices = @(Read-SavedDevices $prefix); Refused = 0
            Waiting = (Read-Waiting) # {Time: by SIMOLA's clock; Results; Guessed: with the offset of last time}
            LastSent = $null; Problem = ''
        }
        if (Test-Path $ClockFile) {
            $saved = [System.IO.File]::ReadAllText($ClockFile, $Utf8).Trim()
            if ($saved -match '^-?\d{1,15}$') { $S.Offset = [long]$saved; $S.SavedOffset = [long]$saved }
        }
        Write-Log "started, version $Version, $($S.Devices.Count) devices known, $($S.Waiting.Count) rounds waiting"
        [void](Send-Rounds $S @()) # SIMOLA's time and the list come first

        $minute = 60000
        $second = 1000 * $SecondOfMinute
        while ($true) {
            $time = (Get-Now $S) + $S.Offset
            $next = ([Math]::Floor([double]($time - $second) / $minute) + 1) * $minute + $second
            Start-Sleep -Milliseconds ([int][Math]::Max(1, [Math]::Min($minute, $next - $time)))

            $count = $S.Devices.Count
            $up = 0
            if ($count -gt 0) {
                $item = @{ Time = [long]((Get-Now $S) + $S.Offset); Results = ''; Guessed = (-not $S.Known) }
                $round = Invoke-Round $S.Devices $prefix
                $item.Results = $round.Results
                $up = $round.Up
                $sent = Send-Rounds $S @($item)
                if (-not $sent) { Add-Waiting $S $item }
            }
            else { $sent = Send-Rounds $S @() }
            if ($sent -and $S.Waiting.Count -gt 0) { Send-Waiting $S }
            Save-Status $S $up $count
        }
    }
    catch {
        Write-Log "stopped: $($_.Exception.Message) (line $($_.InvocationInfo.ScriptLineNumber))"
        throw
    }
    finally { $lock.Dispose() }
}

# ------------------------------------------------------------------------------------------------------ by hand
function Assert-Administrator {
    $me = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'This needs a PowerShell window that was opened with "Run as administrator".'
    }
}

function Read-Key {
    if ($env:SIMOLA_AWOS_KEY) { return $env:SIMOLA_AWOS_KEY } # for the automatic tests
    $hidden = Read-Host 'Paste the key from SIMOLA (Admin, Kunci aplikasi). It stays hidden' -AsSecureString
    $pointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($hidden)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($pointer).Trim() }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($pointer) }
}

function Stop-Checking {
    if (Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue) {
        Stop-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    }
    # until it has let go of its files
    for ($i = 0; $i -lt 20 -and (Test-Path $LockFile); $i++) {
        try { Remove-Item -Force $LockFile; break } catch { Start-Sleep -Seconds 1 }
    }
}

function Install-Program {
    Assert-Administrator
    if (-not $Network) { $script:Network = Read-Host 'The AWOS network, such as 10.1.2.0/24' }
    $prefix = Get-NetworkPrefix $script:Network
    $address = $Url.TrimEnd('/')
    # the key only ever travels encrypted; this computer itself is for the automatic tests
    if ($address -notmatch '^https://[a-z0-9.-]+$' -and $address -notmatch '^http://127\.0\.0\.1:\d+$') {
        throw "'$Url' is refused: it must start with https://"
    }
    if ($System -notmatch '^[A-Z0-9-]{1,40}$') { throw "'$System' is not a system's code." }
    $key = Read-Key
    if ($key -notmatch '^simola_[A-Za-z0-9_-]{20,100}$') { throw 'That is not a key of SIMOLA. Nothing was installed.' }
    $config = @{ url = $address; system = $System; network = $script:Network; key = $key }

    Write-Host 'Asking SIMOLA for the list of devices ...'
    try { $answer = Send-Message $config ([DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()) @() }
    catch { throw "$((Get-Failure $_).Text). Nothing was installed." }
    $read = Read-Devices $answer $prefix
    Write-Host "  $(@($read.Devices).Count) devices to check in this network."
    if ($read.Refused) { Write-Host "  $($read.Refused) others are outside it and will not be checked." }
    if (-not (Test-Connected $prefix)) { Write-Host "  Note: this PC has no address in $($script:Network) right now." }

    Stop-Checking
    Remove-Item -Force $StatusFile -ErrorAction SilentlyContinue
    New-Item -ItemType Directory -Force $ProgramDir | Out-Null
    New-Item -ItemType Directory -Force $DataDir | Out-Null
    # Only Windows itself, administrators and the account it runs as (Local Service) can look into its data folder
    & "$env:SystemRoot\System32\icacls.exe" $DataDir /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' `
        '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-19:(OI)(CI)M' /Q | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'The rights of the data folder could not be set. Nothing is running.' }
    if ($PSCommandPath -ne $ProgramFile) { Copy-Item -Force $PSCommandPath $ProgramFile }
    Unblock-File $ProgramFile
    [System.IO.File]::WriteAllText($ConfigFile, ($config | ConvertTo-Json), $Utf8)

    $shell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $what = New-ScheduledTaskAction -Execute $shell `
        -Argument "-NoProfile -NonInteractive -ExecutionPolicy Bypass -File `"$ProgramFile`" -Run"
    # with Windows, and every 5 minutes in case it stopped; while it runs, a second one isn't started
    $when = @(
        (New-ScheduledTaskTrigger -AtStartup),
        (New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5))
    )
    $who = New-ScheduledTaskPrincipal -UserId 'LOCALSERVICE' -LogonType ServiceAccount
    $how = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
    Register-ScheduledTask -TaskName $TaskName -Action $what -Trigger $when -Principal $who -Settings $how `
        -Description 'Pings the AWOS devices ticked in SIMOLA once a minute and sends the results to SIMOLA.' | Out-Null
    Start-ScheduledTask -TaskName $TaskName
    Write-Host 'Installed. Waiting for the first round (up to 2 minutes) ...'
    for ($i = 0; $i -lt 120 -and -not (Test-Path $StatusFile); $i++) { Start-Sleep -Seconds 1 }
    Show-Status
}

function Show-Status {
    $task = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if (-not $task) { Write-Host 'Not installed on this computer, or this window has no administrator rights.'; return }
    Write-Host "Task:              $($task.State)"
    if (Test-Path $StatusFile -ErrorAction SilentlyContinue) {
        Get-Content $StatusFile | ForEach-Object { Write-Host $_ }
    }
    else { Write-Host 'No round yet, or this window has no administrator rights.' }
    if (Test-Path $LogFile -ErrorAction SilentlyContinue) {
        Write-Host ''
        Write-Host 'The newest lines of its log:'
        Get-Content $LogFile -Tail 8 | ForEach-Object { Write-Host "  $_" }
    }
}

function Test-Round {
    $config = Read-Config
    $prefix = Get-NetworkPrefix $config.network
    $devices = @(Read-SavedDevices $prefix)
    if (-not (Test-Connected $prefix)) { Write-Host "This PC has no address in $($config.network) right now." }
    if ($devices.Count -eq 0) { Write-Host 'There is no list of devices yet.'; return }
    (Invoke-Round $devices $prefix).Lines | ForEach-Object { Write-Host "  $_" }
    Write-Host 'Nothing was sent.'
}

function Remove-Program {
    Assert-Administrator
    Stop-Checking
    foreach ($dir in @($ProgramDir, $DataDir)) { if (Test-Path $dir) { Remove-Item -Recurse -Force $dir } }
    Write-Host 'Removed: the task, the program, the key and everything it had kept.'
    Write-Host 'Now turn its key off in SIMOLA (Admin, Kunci aplikasi).'
}

[System.Net.ServicePointManager]::SecurityProtocol = [System.Net.SecurityProtocolType]::Tls12
[System.Net.ServicePointManager]::Expect100Continue = $false
try {
    if ($Run) { Start-Checking }
    elseif ($Install) { Install-Program }
    elseif ($Test) { Test-Round }
    elseif ($Remove) { Remove-Program }
    else { Show-Status }
}
catch {
    Write-Host $_.Exception.Message
    exit 1
}
