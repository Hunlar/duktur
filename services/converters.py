from PIL import Image, ImageOps
import fitz
from docx import Document

def images_to_pdf(paths, output_path):
    images=[]
    try:
        for path in paths:
            with Image.open(path) as im:
                images.append(ImageOps.exif_transpose(im).convert("RGB").copy())
        if not images:
            raise ValueError("Dönüştürülecek fotoğraf bulunamadı.")
        images[0].save(output_path,"PDF",save_all=True,append_images=images[1:])
    finally:
        for im in images: im.close()

def pdf_to_docx(pdf_path, output_path):
    docx=Document()
    with fitz.open(pdf_path) as pdf:
        for i,page in enumerate(pdf):
            content=page.get_text("text").strip()
            if i: docx.add_page_break()
            if content:
                for line in content.splitlines():
                    if line.strip(): docx.add_paragraph(line)
            else:
                docx.add_paragraph("[Bu sayfada çıkarılabilir metin bulunamadı. Taranmış PDF için OCR gerekir.]")
    docx.save(output_path)
