import os
import subprocess
import sys
import tempfile
from pypdf import PdfReader

PS_OCR_SCRIPT = r"""
param(
    [Parameter(Mandatory=$true)][string]$ImageDir,
    [Parameter(Mandatory=$true)][string]$OutputFile
)

Add-Type -AssemblyName System.Runtime.WindowsRuntime

$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

[Windows.Storage.Streams.IRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Globalization, ContentType = WindowsRuntime] | Out-Null

$lang = New-Object Windows.Globalization.Language("en-US")
$ocrEngine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang)
if ($null -eq $ocrEngine) {
    throw "Failed to initialize Windows en-US OCR engine."
}

$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$writer = New-Object System.IO.StreamWriter($OutputFile, $false, $utf8NoBom)

try {
    $files = Get-ChildItem -Path $ImageDir -File | Where-Object { $_.Extension -match '^\.(jpg|jpeg|png|bmp|tif|tiff)$' } | Sort-Object Name
    $count = 0
    foreach ($f in $files) {
        $count++
        $pageNum = [int]($f.BaseName.Split('_')[0])
        $writer.WriteLine("--- [Page $pageNum] ---")

        try {
            $fs = [System.IO.File]::OpenRead($f.FullName)
            try {
                $stream = [System.IO.WindowsRuntimeStreamExtensions]::AsRandomAccessStream($fs)
                try {
                    $decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
                    $bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
                    try {
                        $result = Await ($ocrEngine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
                        foreach ($line in $result.Lines) {
                            $writer.WriteLine($line.Text)
                        }
                    } finally {
                        $bitmap.Dispose()
                    }
                } finally {
                    $stream.Dispose()
                }
            } finally {
                $fs.Dispose()
            }
        } catch {
            Write-Warning "OCR failed on $($f.Name): $($_.Exception.Message)"
        }

        $writer.WriteLine("")
        if ($count % 30 -eq 0) {
            Write-Output "OCR processed $count / $($files.Count) pages..."
        }
    }
} finally {
    $writer.Dispose()
}
Write-Output "OCR completed: $count pages written to $OutputFile"
"""


def main():
    candidates = ["robinson_crusoe.pdf", "robinson_crusoe.pdf.pdf"]
    pdf_path = next((p for p in candidates if os.path.exists(p)), None)
    if not pdf_path:
        print("找不到 robinson_crusoe.pdf 或 robinson_crusoe.pdf.pdf")
        sys.exit(1)

    image_dir = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="crusoe_pages_")
    os.makedirs(image_dir, exist_ok=True)

    reader = PdfReader(pdf_path)
    total_pages = len(reader.pages)
    print(f"正在從 {pdf_path} 匯出 {total_pages} 頁圖片至 {image_dir} ...")

    for idx, page in enumerate(reader.pages, start=1):
        if not page.images:
            continue
        img = page.images[0]
        ext = os.path.splitext(img.name)[1] or ".jpg"
        out_img = os.path.join(image_dir, f"{idx:03d}_page{ext}")
        if not os.path.exists(out_img):
            with open(out_img, "wb") as f:
                f.write(img.data)

    ps_path = os.path.join(os.path.dirname(os.path.abspath(image_dir)), "_run_ocr.ps1")
    with open(ps_path, "w", encoding="utf-8") as f:
        f.write(PS_OCR_SCRIPT)

    output_txt = os.path.abspath("robinson_crusoe_paged.txt")
    cmd = [
        "powershell",
        "-ExecutionPolicy",
        "Bypass",
        "-File",
        ps_path,
        "-ImageDir",
        image_dir,
        "-OutputFile",
        output_txt,
    ]
    subprocess.check_call(cmd)


if __name__ == "__main__":
    main()
