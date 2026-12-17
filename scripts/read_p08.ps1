param([Parameter(Mandatory)][int]$Port)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$dll = Join-Path $env:ProgramFiles 'Microsoft Power BI Desktop/bin/Microsoft.PowerBI.AdomdClient.dll'
[void][Reflection.Assembly]::LoadFrom($dll)
$connection = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$Port")
$connection.Open()
try {
    $queries = [Console]::In.ReadToEnd() | ConvertFrom-Json
    foreach ($query in $queries) {
        $command = $connection.CreateCommand()
        $command.CommandText = $query
        $reader = $command.ExecuteReader()
        try {
            while ($reader.Read()) {
                $row = for ($i=0; $i -lt $reader.FieldCount; $i++) {
                    if ($reader.IsDBNull($i)) { '' }
                    else { [Convert]::ToString($reader.GetValue($i), [Globalization.CultureInfo]::InvariantCulture) }
                }
                [Console]::WriteLine(($row -join "`t"))
            }
        } finally { $reader.Close() }
    }
} finally { $connection.Close() }
