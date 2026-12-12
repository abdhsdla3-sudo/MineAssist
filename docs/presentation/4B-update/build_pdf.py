"""Package the reviewed slide PNGs as a fixed-layout submission PDF."""
from pathlib import Path
import pymupdf

ROOT = Path(__file__).resolve().parent


def main():
    sources = [ROOT / "slides" / f"slide-{i:02}.png" for i in range(1, 6)]
    for source in sources:
        if not source.is_file():
            raise FileNotFoundError(source)
    with pymupdf.open() as document:
        for source in sources:
            page = document.new_page(width=960, height=540)
            page.insert_image(page.rect, filename=str(source))
        document.set_metadata({
            "title": "MineAssist 4B 모델 경량화와 미세 조정",
            "subject": "기존 발표 이후 보완 5장",
            "author": "abdhs3",
            "keywords": "MineAssist, 4B, QLoRA, LLMfinal",
        })
        output = ROOT / "MineAssist-4B-보완발표.pdf"
        document.save(output, deflate=True)
    with pymupdf.open(output) as verified:
        if len(verified) != 5:
            raise ValueError("Expected five slides")
    print(output)


if __name__ == "__main__":
    main()
