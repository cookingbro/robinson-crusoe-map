import os
import sys
import subprocess


def ensure_pypdf():
    try:
        import pypdf  # noqa: F401
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pypdf"])


def main():
    ensure_pypdf()
    from pypdf import PdfReader

    candidates = ["robinson_crusoe.pdf", "robinson_crusoe.pdf.pdf"]
    pdf_path = next((p for p in candidates if os.path.exists(p)), None)
    if not pdf_path:
        print("找不到 robinson_crusoe.pdf 或 robinson_crusoe.pdf.pdf")
        sys.exit(1)

    output_path = "robinson_crusoe_paged.txt"
    reader = PdfReader(pdf_path)
    total_pages = len(reader.pages)
    total_chars = 0
    non_empty_pages = 0

    with open(output_path, "w", encoding="utf-8") as f:
        for idx, page in enumerate(reader.pages, start=1):
            text = page.extract_text() or ""
            stripped = text.strip()
            if stripped:
                non_empty_pages += 1
                total_chars += len(stripped)
            f.write(f"--- [Page {idx}] ---\n")
            f.write(text)
            if not text.endswith("\n"):
                f.write("\n")
            f.write("\n")

    print(f"來源檔案: {pdf_path}")
    print(f"總頁數: {total_pages}")
    print(f"含文字頁數: {non_empty_pages}")
    print(f"總字元數: {total_chars}")
    print(f"輸出檔案: {output_path}")

    if total_chars < 100 or (total_pages > 0 and total_chars / total_pages < 20):
        print("警告：轉換後文字幾乎為空，這份 PDF 可能是純圖片掃描檔！")


if __name__ == "__main__":
    main()
