# converter.py
# Converte um CPK.pdf em CPK_convertido.xlsx pegando as MEDIÇÕES
# (os valores listados após "UCL: ...  LCL: ...") de cada característica.
#
# REGRA (Keyence):
# - A coluna Ferramenta só deve ser preenchida se o TOOLS contiver código iniciando com "K"
# - Caso contrário, Ferramenta fica vazia ("")
#
# Uso:
#   python converter.py --cpk "caminho/CPK.pdf" --excel-out "caminho/CPK_convertido.xlsx" [--num-medicoes 10]

import os
import re
import argparse

import pdfplumber
import pandas as pd

DEFAULT_NUM_MEDICOES = 10


# ---------------------- utils ----------------------
def clean_text(s: str) -> str:
    if s is None:
        return ""
    s = s.replace("\xa0", " ").replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"[ \t]+", " ", s).strip()
    return s.replace("º", "°")


# ---------------------- parsing ----------------------
HEADER_RE = re.compile(r"(?mi)^\s*Part Number\s+Characteristic\b")
UCL_ROW_RE = re.compile(r"(?mi)^\s*UCL\s*:\s*.*?LCL\s*:\s*.*?$")

# Aceita "NN.", "NN)", ou só "NN" antes do texto; ancora antes das 3 colunas numéricas (Avg/Min/Max)
TITLE_IN_LINE_RE = re.compile(
    r"(?mi)(?P<title>(?:\d{6,}\s+DWG_[A-Z0-9_]+\s+)?\d{1,3}\s*(?:[.)])?\s+.+?)(?=\s+\d+\s+\d+(?:[.,]\d+)\s+\d+(?:[.,]\d+))"
)

TITLE_PREFIX_JUNK = re.compile(r"^\d{6,}\s+DWG_[A-Z0-9_]+\s+", re.I)

# Linha de TOOLS
TOOLS_LINE_RE = re.compile(r"(?mis)TOOLS?\s*:\s*([A-Z0-9\-\s]+)")

# Captura códigos que começam com K (K20, K41, K123 etc.)
K_TOOL_CODE_RE = re.compile(r"\bK\s*[-]?\s*(\d{1,4})\b", re.I)


def split_blocks(fulltext: str):
    """Corta o texto em blocos a partir de cada cabeçalho 'Part Number  Characteristic'."""
    idxs = [m.start() for m in HEADER_RE.finditer(fulltext)]
    if not idxs:
        return []
    blocks = []
    for i, s in enumerate(idxs):
        e = idxs[i + 1] if i + 1 < len(idxs) else len(fulltext)
        blocks.append(fulltext[s:e])
    return blocks


def _normalize_title(raw: str) -> str:
    """Remove lixo à esquerda e força formato 'NN. Título' (zero-pad em 2)."""
    s = clean_text(raw)
    s = TITLE_PREFIX_JUNK.sub("", s)  # remove "304910 DWG_... "
    m = re.match(r"^\s*(\d{1,3})\s*(?:[.)])?\s*(.+)$", s)
    if not m:
        return s or "N/A"
    num = int(m.group(1))
    rest = re.sub(r"\s+", " ", m.group(2)).strip()
    return f"{num:02d}. {rest}"


def parse_title(block: str) -> str:
    """
    Dentro do bloco, pega a linha do cabeçalho da variável (ex.: '03 Len 4x3 ...')
    mesmo quando não há ponto após o número. Evita confundir com linhas só numéricas.
    """
    head_lines = (block or "").splitlines()[:20]
    head = "\n".join(head_lines)

    m = TITLE_IN_LINE_RE.search(head)
    if m:
        return _normalize_title(m.group("title"))

    for ln in head_lines:
        s = clean_text(ln)
        m2 = re.match(r"^\s*(\d{1,3})\s*(?:[.)]\s*|\s+)(.+)$", s)
        if not m2:
            continue
        rest = m2.group(2).strip()
        if re.search(r"[A-Za-zÀ-ÿ]", rest):
            return _normalize_title(s)

    m3 = re.search(
        r"(?mi)((?:\d{6,}\s+DWG_[A-Z0-9_]+\s+)?\d{1,3}\s*(?:[.)])?\s+.+)", head
    )
    if m3 and re.search(r"[A-Za-zÀ-ÿ]", m3.group(1)):
        return _normalize_title(m3.group(1))

    return "N/A"


def parse_tool_only_k(block: str) -> str:
    m = TOOLS_LINE_RE.search(block or "")
    if not m:
        return ""

    tools_line = clean_text(m.group(1))

    mk = K_TOOL_CODE_RE.search(tools_line)
    if not mk:
        return ""

    # normaliza tudo para "K<digitos>"
    return f"K{mk.group(1)}"


def extract_medicoes(block: str, n: int) -> list[str]:
    """
    Depois da linha 'UCL: ...  LCL: ...' pegue APENAS os decimais da grade.
    Filtra por LSL/USL do bloco para descartar valores estranhos.
    """
    m = UCL_ROW_RE.search(block)
    if not m:
        return []

    tail = block[m.end() :]  # texto após UCL/LCL
    tail = re.split(HEADER_RE, tail)[0]  # corta próximo bloco

    def _f(rx):
        mm = re.search(rx, block, re.I)
        return float(mm.group(1).replace(",", ".")) if mm else None

    lsl = _f(r"\bLSL\s*[:=]\s*(-?\d+(?:[.,]\d+)?)")
    usl = _f(r"\bUSL\s*[:=]\s*(-?\d+(?:[.,]\d+)?)")

    toks = re.findall(r"[-+]?\d+(?:[.,]\d+)", tail)
    vals = [t.replace(",", ".") for t in toks if "." in t]

    if lsl is not None and usl is not None and usl > lsl:
        pad = 0.1 * (usl - lsl)
        lo, hi = lsl - pad, usl + pad
        vals = [v for v in vals if lo <= float(v) <= hi]

    return vals[: max(0, n)]


# ---------------------- extração principal ----------------------
def extract_data_from_cpk(pdf_path: str, num_medicoes: int) -> list[dict]:
    print(f"[converter] Lendo CPK: {pdf_path}")
    with pdfplumber.open(pdf_path) as pdf:
        text = "\n".join(
            clean_text(page.extract_text(x_tolerance=2) or "") for page in pdf.pages
        )

    lot = re.search(r"(?mi)\bLot Number:\s*(\S+)", text)
    lot_number = lot.group(1) if lot else "N/A"
    print(f"[converter] Lote: {lot_number}")

    blocks = split_blocks(text)
    if not blocks:
        raise RuntimeError("Nenhum bloco de característica foi encontrado no PDF.")
    print(f"[converter] Blocos encontrados: {len(blocks)}")

    rows = []
    for b in blocks:
        title = parse_title(b)
        vals = extract_medicoes(b, n=num_medicoes)
        if not vals:
            continue

        if "TOOLS:" in b:
            print("DEBUG BLOCO TOOLS >>>", b)

        tool_k = parse_tool_only_k(b)  # ✅ só K*

        rows.append(
            {
                "Lote": lot_number,
                "Caracteristica": title,
                "Ferramenta": tool_k,  # "" se não for K
                "Medicoes": "; ".join(vals),
            }
        )

    kcount = sum(1 for r in rows if str(r.get("Ferramenta","")).strip().upper().startswith("K"))
    print(f"[converter] Linhas com Ferramenta K*: {kcount}/{len(rows)}")

    
    return rows


# ---------------------- salvar ----------------------
def save_excel(dados: list[dict], excel_out: str):
    os.makedirs(os.path.dirname(os.path.abspath(excel_out)) or ".", exist_ok=True)
    df = pd.DataFrame(dados)
    if df.empty:
        raise RuntimeError("Nenhum dado válido com medições foi encontrado.")
    df.to_excel(excel_out, index=False)
    print(f"[converter] Excel salvo em: {os.path.abspath(excel_out)}")


# ---------------------- CLI ----------------------
def main():
    ap = argparse.ArgumentParser(
        description="Extrai MEDIÇÕES do CPK.pdf e salva em Excel (headless)."
    )
    ap.add_argument("--cpk", required=True, help="Caminho do CPK.pdf")
    ap.add_argument("--excel-out", required=True, help="Caminho de saída do Excel")
    ap.add_argument(
        "--num-medicoes",
        type=int,
        default=DEFAULT_NUM_MEDICOES,
        help="Quantas medições por característica",
    )
    args = ap.parse_args()

    dados = extract_data_from_cpk(args.cpk, num_medicoes=args.num_medicoes)
    save_excel(dados, args.excel_out)


if __name__ == "__main__":
    main()
