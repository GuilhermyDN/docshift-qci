# cpk_to_docx_sign.py
# Requisitos: pip install PyMuPDF python-docx
# Uso:
#   python cpk_to_docx_sign.py --cpk "CPK.pdf" --signature "assinatura.png" --out "CPK_assinado.docx" --date "24/03/2025"

import os
import argparse
import datetime as _dt
import fitz  # PyMuPDF
from docx import Document
from docx.shared import Inches

def _today_br() -> str:
    return _dt.date.today().strftime("%d/%m/%Y")

def _find_label(page: fitz.Page, labels: list[str], clip: fitz.Rect | None):
    """Busca o primeiro rótulo que existir, tentando variações com/sem ':' e caixa."""
    for lab in labels:
        rects = page.search_for(lab, clip=clip)
        if rects:
            return rects[0]
    return None

def sign_pdf(cpk_pdf: str, signature_img: str, date_text: str | None) -> str:
    """Insere imagem em 'Inspector QC' e data em 'Date' na última página e salva no próprio PDF."""
    doc = fitz.open(cpk_pdf)
    page = doc[-1]
    W, H = page.rect.width, page.rect.height

    # faixa inferior da página
    search_band = fitz.Rect(0, H * 0.65, W, H)

    # Procurar "Inspector QC" (com e sem dois-pontos, variações de caixa)
    inspector_rect = _find_label(
        page,
        ["Inspector QC:", "Inspector QC", "INSPECTOR QC:", "INSPECTOR QC"],
        search_band,
    )
    # Procurar "Date"
    date_rect = _find_label(
        page,
        ["Date:", "Date", "DATE:", "DATE"],
        search_band,
    )

    # Inserir assinatura à direita de "Inspector QC"
    if inspector_rect and os.path.exists(signature_img):
        try:
            pm = fitz.Pixmap(signature_img)
            ratio = pm.height / pm.width if pm.width else 0.35
        except Exception:
            ratio = 0.35  # fallback
        sig_w = 180  # ~2.5in
        sig_h = max(30, sig_w * ratio)
        x0 = inspector_rect.x1 + 10
        y0 = inspector_rect.y0 - 6
        sig_box = fitz.Rect(x0, y0, x0 + sig_w, y0 + sig_h)
        page.insert_image(sig_box, filename=signature_img, keep_proportion=True)

    # Inserir data à direita de "Date"
    if date_rect:
        txt = (date_text or _today_br()).strip()
        if txt:
            page.insert_text(
                (date_rect.x1 + 10, date_rect.y1 - 1),
                txt,
                fontname="helv",
                fontsize=10,
                color=(0, 0, 0),
            )

    # Salvar alterações no próprio PDF
    try:
        doc.saveIncr()  # incremental quando possível
    except Exception:
        doc.save(cpk_pdf)  # fallback: sobrescreve
    finally:
        doc.close()

    return cpk_pdf

def pdf_to_docx(pdf_path: str, out_docx: str):
    """Converte cada página do PDF em imagem e monta um DOCX."""
    doc_pdf = fitz.open(pdf_path)
    docx = Document()

    for i, page in enumerate(doc_pdf):
        # ~200–220 DPI equivalente
        zoom = 2.0
        mat = fitz.Matrix(zoom, zoom)
        pix = page.get_pixmap(matrix=mat, alpha=False)

        tmp_img = os.path.join(os.path.dirname(out_docx) or ".", f"__pg_{i+1}.png")
        pix.save(tmp_img)

        docx.add_picture(tmp_img, width=Inches(6.8))
        if i != len(doc_pdf) - 1:
            docx.add_page_break()

        try:
            os.remove(tmp_img)
        except Exception:
            pass

    docx.save(out_docx)
    doc_pdf.close()

def main():
    ap = argparse.ArgumentParser(description="Assina CPK.pdf (Inspector QC/Date) e exporta para DOCX.")
    ap.add_argument("--cpk", required=True, help="Caminho do CPK.pdf")
    ap.add_argument("--signature", required=True, help="Imagem de assinatura (PNG/JPG, ideal fundo transparente)")
    ap.add_argument("--out", required=True, help="DOCX de saída")
    ap.add_argument("--date", default="", help="Data (dd/mm/aaaa). Default = hoje")
    args = ap.parse_args()

    date_text = args.date.strip() or _today_br()
    signed_pdf_path = sign_pdf(args.cpk, args.signature, date_text)
    pdf_to_docx(signed_pdf_path, args.out)
    print(f"[ok] Gerado: {args.out}")

if __name__ == "__main__":
    main()
