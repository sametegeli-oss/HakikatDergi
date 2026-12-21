# Node.js ve Python olmadan yalnızca Windows PowerShell ile çalışan yerel sunucu + CORS proxy
$port = 8080
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$types = @{
  '.html'='text/html; charset=utf-8'; '.js'='text/javascript; charset=utf-8';
  '.webmanifest'='application/manifest+json'; '.svg'='image/svg+xml';
  '.png'='image/png'; '.json'='application/json'; '.md'='text/plain; charset=utf-8'
}
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$listener = New-Object System.Net.HttpListener
$listener.Prefixes.Add("http://localhost:$port/")
$listener.Start()
Write-Host "Hakikat Okuyucu hazir: http://localhost:$port"
Write-Host "Kapatmak icin pencereyi kapatin veya Ctrl+C basin."

try {
  while ($listener.IsListening) {
    $ctx = $listener.GetContext()
    $req = $ctx.Request; $res = $ctx.Response
    try {
      $raw = $req.RawUrl
      $idx = $raw.IndexOf('/hk/')
      if ($idx -ge 0) {
        $target = 'https://www.hakikat.com/' + $raw.Substring($idx + 4)
        $wc = New-Object System.Net.WebClient
        $wc.Headers['User-Agent'] = 'Mozilla/5.0 (Linux; Android 13) HakikatOkuyucu'
        $bytes = $wc.DownloadData($target)
        $res.StatusCode = 200
        $res.ContentType = 'text/html; charset=utf-8'
        $res.AddHeader('Access-Control-Allow-Origin', '*')
        $res.AddHeader('Cache-Control', 'no-store')
        $res.OutputStream.Write($bytes, 0, $bytes.Length)
      } else {
        $rel = [Uri]::UnescapeDataString(($raw -split '\?')[0]).TrimStart('/')
        if (-not $rel) { $rel = 'index.html' }
        $full = [IO.Path]::GetFullPath((Join-Path $root $rel))
        if ($full.StartsWith($root) -and (Test-Path $full -PathType Leaf)) {
          $bytes = [IO.File]::ReadAllBytes($full)
          $ext = [IO.Path]::GetExtension($full).ToLower()
          $res.StatusCode = 200
          $res.ContentType = if ($types.ContainsKey($ext)) { $types[$ext] } else { 'application/octet-stream' }
          $res.OutputStream.Write($bytes, 0, $bytes.Length)
        } else {
          $res.StatusCode = 404
        }
      }
    } catch {
      $res.StatusCode = 502
      $err = [Text.Encoding]::UTF8.GetBytes("Proxy hatasi: $($_.Exception.Message)")
      $res.OutputStream.Write($err, 0, $err.Length)
    } finally {
      $res.OutputStream.Close()
    }
  }
} finally {
  $listener.Stop()
}
