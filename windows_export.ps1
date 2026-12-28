# Convert an offline, authorized Windows event export to the LoginWatch CSV schema.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Source,
    [Parameter(Mandatory)][string]$Destination
)
$ErrorActionPreference = 'Stop'
$inputPath = (Resolve-Path -LiteralPath $Source).Path
if ([IO.Path]::GetExtension($Destination) -ne '.csv') { throw 'Choose a .csv destination.' }
if (Test-Path -LiteralPath $Destination) { throw 'Destination exists. Use a new file.' }

function Convert-LoginWatchEvent {
    param([System.Xml.XmlElement]$EventElement)
    $code = $EventElement.System.EventID.InnerText
    if (-not $code) { $code = [string]$EventElement.System.EventID }
    if ($code -notin '4624','4625') { return }
    $fields = @{}
    foreach ($field in $EventElement.EventData.Data) {
        $fields[$field.GetAttribute('Name')] = $field.InnerText
    }
    $instant = [DateTimeOffset]::Parse($EventElement.System.TimeCreated.SystemTime)
    [pscustomobject]@{
        TimeCreated = $instant.UtcDateTime.ToString('yyyy-MM-ddTHH:mm:ssZ')
        TargetUserName = $fields['TargetUserName']
        IpAddress = $fields['IpAddress']
        EventID = $code
    }
}

function Read-LoginWatchExport {
    switch ([IO.Path]::GetExtension($inputPath)) {
        '.evtx' {
            Get-WinEvent -FilterHashtable @{Path=$inputPath; Id=4624,4625} -Oldest | ForEach-Object {
                $entry = [xml]$_.ToXml()
                Convert-LoginWatchEvent $entry.DocumentElement
            }
        }
        '.xml' {
            $doc = New-Object System.Xml.XmlDocument
            $doc.XmlResolver = $null
            $settings = New-Object System.Xml.XmlReaderSettings
            $settings.DtdProcessing = [System.Xml.DtdProcessing]::Prohibit
            $reader = [System.Xml.XmlReader]::Create($inputPath, $settings)
            try { $doc.Load($reader) } finally { $reader.Dispose() }
            foreach ($eventNode in $doc.SelectNodes("//*[local-name()='Event']")) {
                Convert-LoginWatchEvent $eventNode
            }
        }
        default { throw 'Expected an offline .xml or .evtx file.' }
    }
}
Read-LoginWatchExport | Export-Csv -LiteralPath $Destination -NoClobber -Encoding utf8 -NoTypeInformation
