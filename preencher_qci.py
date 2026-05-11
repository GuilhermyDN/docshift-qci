# preencher_qci.py
# Preenche QS e MEASURED no QCI.pdf a partir do CPK_convertido.xlsx (PyMuPDF).
# Regras:
#  - Preserva o layout (não apaga nada, não deleta anotações quando preserve=1)
#  - Limita a janela de busca de slots até o PRÓXIMO TÍTULO (evita duplicar)
#  - Measured: preenche TODOS os sublinhados/anotações; caso contrário 1 valor
#  - Medição zero (0/0.0/0,00) vira "Pass"
#  - Ao concluir, apaga o arquivo Excel de entrada
#  - --trace-angle15 imprime candidatos/slots/valores só para o item Angle 15
#
# CORREÇÃO (Keyence):
#  - Se "Ferramenta/QS" for um placeholder genérico (ex: "Importação Keyence"),
#    NÃO escreve QS no PDF (para não induzir o inspetor).

import re
import os
import argparse
import unicodedata
import statistics
import difflib
from typing import List, Dict, Any
import sys, io

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import pandas as pd
import fitz  # PyMuPDF

try:
    from rapidfuzz import fuzz
    HAVE_RF = True
except Exception:
    HAVE_RF = False

# ---------- Normalização / fuzzy ----------
SYNONYMS = {
    "len": "length","wid": "width","dia": "diameter","dist": "distance","thk": "thickness",
    "ang": "angle","sq": "square","comprimento": "length","largura": "width","altura": "height",
    "espessura": "thickness","angulos": "angle","angulo": "angle","ângulo": "angle","angul": "angle",
    "visual": "visual","diametro": "diameter","diâmetro": "diameter","distancia": "distance","distância": "distance",
    "width": "width","length": "length","height": "height","diameter": "diameter","distance": "distance",
    "thickness": "thickness","angle": "angle","square": "square",
}

def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))

def canonical_tokens(s: str) -> List[str]:
    s = strip_accents(str(s).lower())
    s = re.sub(r"^\s*\d{1,3}\s*(?:[.)]\s*|\s+)", "", s)
    s = s.replace(",", ".")
    toks = re.findall(r"[a-z]+|\d+(?:\.\d+)?|x", s)
    return [SYNONYMS.get(t, t) if t.isalpha() else t for t in toks]

def canonical_string(s: str) -> str:
    return " ".join(canonical_tokens(s))

def fuzzy_score(a: str, b: str) -> float:
    if HAVE_RF: return float(fuzz.token_set_ratio(a, b))
    return difflib.SequenceMatcher(None, a, b).ratio() * 100.0

def token_set_contains(q_tokens: List[str], cand_canon: str) -> bool:
    cand = set(cand_canon.split())
    q = [t for t in q_tokens if t not in {"and"}]
    return all(t in cand for t in q)

def leading_index_from_query(s: str):
    m = re.match(r"\s*(\d{1,3})\s*(?:[.)]\s*|\s+)", str(s))
    return int(m.group(1)) if m else None

def leading_index_from_candidate(raw: str):
    m = re.search(r"(?:^|\b)(\d{1,3})\s*(?:[.)]\s*|\s+)", str(raw))
    return int(m.group(1)) if m else None

# ---------- Excel ----------
def normalize_colname(name: str) -> str: return canonical_string(name)

def parse_med_list_from_string(s: str) -> List[str]:
    if s is None: return []
    raw = str(s).strip()
    if not raw: return []
    raw2 = re.sub(r"(?<=\d),(?=\d)", ".", raw)
    parts = re.split(r"[;|/\r\n]+|\s{2,}", raw2) if re.search(r"[;|/\r\n]|\s{2,}", raw2) else [raw2]
    return [p.strip() for p in parts if p.strip() != ""]

def load_excel_rows(excel_path: str) -> List[Dict[str, Any]]:
    df = pd.read_excel(excel_path)
    cols_map = {normalize_colname(c): c for c in df.columns}

    def pick(*names):
        wanted = {normalize_colname(n) for n in names}
        for norm, orig in cols_map.items():
            if norm in wanted: return orig
        raise KeyError(f"Coluna não encontrada. Tente: {names}")

    col_car = pick("Caracteristica", "Característica")
    col_ferr = pick("Ferramenta", "Ferramentas", "QS")

    single_med_col = None
    for alias in ("Medicoes","Medições","Measured","Medida","Valores"):
        key = normalize_colname(alias)
        if key in cols_map: single_med_col = cols_map[key]; break

    med_cols = []
    for c in df.columns:
        cn = normalize_colname(c)
        m = re.match(r"(?:(m|med|measured|val|valor|valores)\s*)?(\d{1,2})$", cn)
        if m: med_cols.append((int(m.group(2)), c))
    med_cols.sort(key=lambda x: x[0])

    rows = []
    for _, r in df.iterrows():
        meds = []
        if med_cols:
            for _, col in med_cols:
                v = r.get(col, None)
                if pd.isna(v): continue
                txt = str(v).strip()
                if txt != "": meds.append(re.sub(r"(?<=\d),(?=\d)", ".", txt))
        elif single_med_col is not None:
            meds = parse_med_list_from_string(r.get(single_med_col, ""))

        rows.append({
            "caracteristica_raw": str(r[col_car]).strip(),
            "caracteristica_tokens": canonical_tokens(r[col_car]),
            "caracteristica": canonical_string(r[col_car]),
            "ferramenta": str(r[col_ferr]).strip() if col_ferr in r else "",
            "med_list": meds,
        })
    return rows

# ---------- PDF helpers ----------
def page_lines_with_bbox(page: fitz.Page):
    words = page.get_text("words")
    words.sort(key=lambda w: (w[5], w[6], w[7], w[0]))
    lines, curr, buff = [], None, []
    for w in words:
        x0,y0,x1,y1,txt,blk,ln,wn = w
        key = (blk, ln)
        if curr is None: curr = key
        if key != curr:
            if buff:
                xs0=min(b[0] for b in buff); ys0=min(b[1] for b in buff)
                xs1=max(b[2] for b in buff); ys1=max(b[3] for b in buff)
                lines.append({"block":curr[0],"line":curr[1],
                              "text":" ".join(b[4] for b in buff),
                              "bbox":(xs0,ys0,xs1,ys1),"words":buff[:]})
                buff.clear()
            curr = key
        buff.append(w)
    if buff:
        xs0=min(b[0] for b in buff); ys0=min(b[1] for b in buff)
        xs1=max(b[2] for b in buff); ys1=max(b[3] for b in buff)
        lines.append({"block":curr[0],"line":curr[1],
                      "text":" ".join(b[4] for b in buff),
                      "bbox":(xs0,ys0,xs1,ys1),"words":buff[:]})
    return lines

def build_span_candidates(lines, span: int):
    cands=[]; n=len(lines)
    for i in range(n):
        acc_raw=[]; acc_canon=[]; xs0=ys0=float("inf"); xs1=ys1=float("-inf")
        for k in range(span):
            j=i+k
            if j>=n: break
            t=lines[j]["text"] or ""; b=lines[j]["bbox"]
            acc_raw.append(t); acc_canon.append(canonical_string(t))
            xs0=min(xs0,b[0]); ys0=min(ys0,b[1]); xs1=max(xs1,b[2]); ys1=max(ys1,b[3])
            cands.append({"start_idx":i,"end_idx":j,"raw":" ".join(acc_raw).strip(),
                          "canon":" ".join(acc_canon).strip(),"bbox":(xs0,ys0,xs1,ys1)})
    return cands

def find_word_bbox(words, variants):
    lowers=[v.lower() for v in variants]
    for x0,y0,x1,y1,txt,blk,ln,wn in words:
        if (txt or "").lower() in lowers: return (x0,y0,x1,y1)
    return None

def find_qs_and_measured_below(page, lines, start_after, y_top, y_bottom):
    qs = qs_line = meas = meas_line = None
    for j in range(start_after, len(lines)):
        x0,y0,x1,y1 = lines[j]["bbox"]
        if y0<y_top: continue
        if y0>y_bottom: break
        txt_low = (lines[j]["text"] or "").lower()
        if qs is None and ("qs" in txt_low):
            qs = find_word_bbox(lines[j]["words"], ["QS:", "QS"]) or (x0, y0, x0+1, y1)
            qs_line = lines[j]
        if meas is None and ("measured" in txt_low):
            meas = find_word_bbox(lines[j]["words"], ["Measured:", "Measured"]) or (x0, y0, x0+1, y1)
            meas_line = lines[j]
        if qs and meas: break

    clip = fitz.Rect(0, y_top, page.rect.x1, y_bottom)
    _flags = getattr(fitz, "TEXT_IGNORECASE", 0)
    if meas is None:
        hits=[]
        try:
            hits += page.search_for("Measured:", clip=clip, flags=_flags)
            hits += page.search_for("Measured",  clip=clip, flags=_flags)
        except Exception:
            hits=[]
        if hits:
            r=hits[0]; meas=(r.x0,r.y0,r.x1,r.y1)
            for ln in lines:
                lx0,ly0,lx1,ly1=ln["bbox"]
                if ly0-2<=r.y0<=ly1+2: meas_line=ln; break
    if qs is None:
        hits=[]
        try:
            hits += page.search_for("QS:", clip=clip, flags=_flags)
            hits += page.search_for("QS",  clip=clip, flags=_flags)
        except Exception:
            hits=[]
        if hits:
            r=hits[0]; qs=(r.x0,r.y0,r.x1,r.y1)
            for ln in lines:
                lx0,ly0,lx1,ly1=ln["bbox"]
                if ly0-2<=r.y0<=ly1+2: qs_line=ln; break
    return (qs, qs_line, meas, meas_line)

def collect_underscore_slots(lines, start_idx, y_top, y_bottom, min_len=3):
    slots=[]
    for j in range(start_idx, len(lines)):
        x0,y0,x1,y1 = lines[j]["bbox"]
        if y0<y_top: continue
        if y0>y_bottom: break
        t=(lines[j]["text"] or "").strip()
        if len(t.replace("_",""))==0 and t.count("_")>=min_len:
            slots.append(fitz.Rect(x0,y0,x1,y1))
    return slots

TITLE_RE = re.compile(r"^\s*\d{1,3}\s*(?:[.)]\s*|\s+)\S")

def next_title_y(lines, start_idx, y_top, page_bottom):
    for j in range(start_idx, len(lines)):
        x0,y0,x1,y1 = lines[j]["bbox"]
        if y0<=y_top: continue
        txt = lines[j]["text"] or ""
        if TITLE_RE.match(txt): return y0
    return page_bottom

def number_band_slots(lines, start_idx, y_top, y_bottom, pad_x=8.0, pad_y=2.0):
    xs=[]; y0s=[]; y1s=[]
    for j in range(start_idx, len(lines)):
        x0,y0,x1,y1 = lines[j]["bbox"]
        if y0<y_top: continue
        if y0>y_bottom: break
        for wx0,wy0,wx1,wy1,txt,blk,ln,wn in lines[j]["words"]:
            if re.fullmatch(r"\d+", txt or ""):
                xs.append((wx0+wx1)/2.0); y0s.append(wy0); y1s.append(wy1)
    if not xs: return []
    xs_sorted=sorted(xs); clusters=[[xs_sorted[0]]]
    for x in xs_sorted[1:]:
        if abs(x-clusters[-1][-1])<=6.0: clusters[-1].append(x)
        else: clusters.append([x])
    xcenters=[statistics.fmean(c) for c in clusters]
    y0_band=min(y0s)-pad_y; y1_band=max(y1s)+pad_y
    return [fitz.Rect(xc-pad_x, y0_band, xc+pad_x, y1_band) for xc in xcenters]

def is_red_rgb(rgb, thr=0.7) -> bool:
    if not rgb: return False
    r,g,b = rgb; return (r>=thr) and (g<=1-thr) and (b<=1-thr)

def collect_red_annots_in_band(page, x_left, x_right, y_top, y_bottom):
    rects=[]; annots=[]; a=page.first_annot
    while a:
        try: r=a.rect
        except Exception: r=None
        if (r and (r.y1>=y_top and r.y0<=y_bottom) and (r.x1>=x_left and r.x0<=x_right)):
            try: colors=a.colors
            except Exception: colors={}
            stroke=colors.get("stroke",None) if isinstance(colors,dict) else None
            fill=colors.get("fill",None) if isinstance(colors,dict) else None
            if (is_red_rgb(stroke,0.7) or is_red_rgb(fill,0.7)) and r.height<26:
                rects.append(r); annots.append(a)
        a=a.next
    if not rects: return [],[]
    rects=sorted(rects, key=lambda rr:(round(rr.y0,1), rr.x0))
    return rects, annots

def rect_iou(a: fitz.Rect, b: fitz.Rect) -> float:
    ix0=max(a.x0,b.x0); iy0=max(a.y0,b.y0)
    ix1=min(a.x1,b.x1); iy1=min(a.y1,b.y1)
    if ix1<=ix0 or iy1<=iy0: return 0.0
    inter=(ix1-ix0)*(iy1-iy0)
    union=a.width*a.height + b.width*b.height - inter
    return inter/union if union>0 else 0.0

def dedupe_slots(slots, tol=1.5, min_sep_y=6.0, min_sep_x=6.0):
    out=[]
    for r in slots:
        keep=True; cx,cy=(r.x0+r.x1)/2.0,(r.y0+r.y1)/2.0
        for q in out:
            if (abs(r.x0-q.x0)<tol and abs(r.y0-q.y0)<tol and
                abs(r.x1-q.x1)<tol and abs(r.y1-q.y1)<tol): keep=False; break
            qcx,qcy=(q.x0+q.x1)/2.0,(q.y0+q.y1)/2.0
            if abs(cx-qcx)<min_sep_x and abs(cy-qcy)<min_sep_y: keep=False; break
        if keep: out.append(r)
    return out

def expand_slot_rects(slots, min_h=12.0, pad_top=2.0, pad_bot=6.0):
    out=[]
    for r in slots:
        h=r.height
        if h<min_h:
            cy=(r.y0+r.y1)/2.0
            y0=cy-(min_h/2.0)-pad_top
            y1=cy+(min_h/2.0)+pad_bot
            out.append(fitz.Rect(r.x0,y0,r.x1,y1))
        else:
            out.append(r + fitz.Rect(0,-pad_top,0,pad_bot))
    return out

# ---------- Helpers específicos de QS Octogonal ----------
def _find_octogonal_qs(lines, start_after, y_top, y_bottom):
    for j in range(start_after, len(lines)):
        x0,y0,x1,y1 = lines[j]["bbox"]
        if y0<y_top: continue
        if y0>y_bottom: break
        low=(lines[j]["text"] or "").lower()
        if "octogon" in low or "octogonal" in low:
            qs_bbox=None
            for wx0,wy0,wx1,wy1,txt,*_ in lines[j]["words"]:
                if (txt or "").lower() in {"qs","qs:"}:
                    qs_bbox=(wx0,wy0,wx1,wy1)
            return qs_bbox, lines[j]
    return None, None

# ---------- Desenho ----------
def draw_qs(page: fitz.Page, token_bbox, text: str, dx=12, font=9):
    x1=token_bbox[2]; y1=token_bbox[3]
    page.insert_text(fitz.Point(x1+dx, y1-1), text, fontname="helv", fontsize=font, color=(0,0,0))

def draw_text_only(page: fitz.Page, rect: fitz.Rect, text: str, font=9):
    page.insert_textbox(rect, text, fontname="helv", fontsize=font, align=1, color=(0,0,0))

# ---------- Assinatura no ALTO da última página ----------
def add_signature_block_high(page: fitz.Page, nome: str, data: str, debug: bool=False):
    W,H = page.rect.width, page.rect.height
    x_margin=70.0; line_len=210.0; label_gap=6.0
    try: meas_rects = page.search_for("Measured")
    except Exception: meas_rects=[]
    if meas_rects: y = max(r.y1 for r in meas_rects) + 60.0
    else: y = H * 0.78
    y = max(220.0, min(y, H - 120.0))
    left_label="Inspector QC:"; right_label="Date:"; FONT="helv"; FS=10
    try: left_w = fitz.get_text_length(left_label, fontname=FONT, fontsize=FS)
    except Exception: left_w = 100.0
    try: right_w = fitz.get_text_length(right_label, fontname=FONT, fontsize=FS)
    except Exception: right_w = 34.0
    xL=x_margin; page.insert_text((xL,y), left_label, fontname=FONT, fontsize=FS, color=(0,0,0))
    x_line_L0 = xL + left_w + label_gap
    page.draw_line(fitz.Point(x_line_L0,y+2), fitz.Point(x_line_L0+line_len,y+2), color=(0,0,0), width=0.6)
    if nome: page.insert_text((x_line_L0+4,y-0.5), nome, fontname=FONT, fontsize=FS, color=(0,0,0))
    xR_label = W - x_margin - (right_w + label_gap + line_len)
    page.insert_text((xR_label,y), right_label, fontname=FONT, fontsize=FS, color=(0,0,0))
    x_line_R0 = xR_label + right_w + label_gap
    page.draw_line(fitz.Point(x_line_R0,y+2), fitz.Point(x_line_R0+line_len,y+2), color=(0,0,0), width=0.6)
    if data: page.insert_text((x_line_R0+4,y-0.5), data, fontname=FONT, fontsize=FS, color=(0,0,0))
    if debug: print(f"[OK] Assinatura posicionada alto em y={y:.1f}.")

# ---------- Núcleo ----------
def process_pdf(pdf_path: str, rows: List[Dict[str,Any]], out_pdf: str,
                fuzz_threshold: int, span: int, win_height: float,
                qs_dx: float, font_size: float, fill_mode: str,
                preserve: bool, debug: bool, trace_angle15: bool = False,
                assinatura_nome: str = "", assinatura_data: str = "",
                strict_idx: bool = True, oct_qscodes: str = "",
                qs_ignore: str = "Importação Keyence"):
    doc = fitz.open(pdf_path)
    written_by_page: list[list[fitz.Rect]] = [[] for _ in range(len(doc))]
    total_matches = 0; total_filled = 0

    qs_ignore_norm = (qs_ignore or "").strip().lower()

    for row in rows:
        car_raw = row["caracteristica_raw"]
        q_tokens = row["caracteristica_tokens"]
        q_canon = row["caracteristica"]
        ferramenta = (row.get("ferramenta") or "").strip()
        med_list = row["med_list"][:]
        q_idx = leading_index_from_query(car_raw)

        # ✅ regra: se for placeholder genérico, não escrever QS
        if ferramenta and qs_ignore_norm and ferramenta.strip().lower() == qs_ignore_norm:
            ferramenta = ""

        is_angle15 = False
        if trace_angle15 and ("angle" in car_raw.lower()) and ((" 15" in car_raw) or (q_idx == 15) or ("15" in car_raw)):
            is_angle15 = True

        best = None; cand_dbg=[]
        for pno in range(len(doc)):
            page = doc[pno]; lines = page_lines_with_bbox(page)
            cands = build_span_candidates(lines, span=span)
            strong = [c for c in cands if token_set_contains(q_tokens, c["canon"])]
            pool = strong or cands
            if strict_idx and q_idx is not None:
                pool = [c for c in pool if leading_index_from_candidate(c["raw"]) == q_idx] or pool
            for c in pool:
                sc = fuzzy_score(q_canon, c["canon"])
                if q_idx is not None:
                    c_idx = leading_index_from_candidate(c["raw"])
                    if c_idx == q_idx: sc += 40.0
                    elif c_idx is not None: sc -= 120.0
                if best is None or sc > best[0]:
                    best = (sc, pno, c["start_idx"], c["end_idx"], c["bbox"], c["raw"])
                if trace_angle15:
                    cand_dbg.append((round(sc,1), pno+1, c["raw"][:120].replace("\n"," ")))
        if not best or best[0] < fuzz_threshold:
            if is_angle15:
                print(f"[TRACE Angle15] sem match (melhor score={best[0] if best else 0:.1f}, fuzz>={fuzz_threshold})")
                for sc,p,txt in sorted(cand_dbg, key=lambda x: -x[0])[:8]:
                    print(f"   cand score={sc} | pág {p} | '{txt}'")
            continue

        score,pno,sidx,eidx,bbox,rawtxt = best
        page = doc[pno]; lines = page_lines_with_bbox(page)
        total_matches += 1
        y_top = bbox[3]; y_limit = y_top + win_height
        y_next_title = next_title_y(lines, eidx+1, y_top, page.rect.y1)
        y_bottom = min(y_limit, y_next_title - 2)
        if debug: print(f"[OK] '{car_raw}' -> pág {pno+1} (score={score:.1f})")

        qs_pos, qs_line, meas_pos, meas_line = find_qs_and_measured_below(page, lines, eidx+1, y_top, y_bottom)
        if debug and (qs_line or meas_line):
            print(f"   anchors: QS={'ok' if qs_line else 'NÃO'} | Measured={'ok' if meas_line else 'NÃO'}")

        changed = False

        # QS (só se for valor real)
        if qs_pos and qs_line:
            qs_text = (ferramenta or "").strip()
            if qs_text:
                draw_qs(page, qs_pos, qs_text, dx=qs_dx, font=font_size)

        # QS Octogonal fixo (opcional)
        if (oct_qscodes or "").strip():
            qs_oct_pos, qs_oct_line = _find_octogonal_qs(lines, eidx + 1, y_top, y_bottom)
            base_box = None
            if qs_oct_pos: base_box = fitz.Rect(*qs_oct_pos)
            else:
                try: hits = page.search_for("Calibrador Octogonal", clip=fitz.Rect(0, y_top, page.rect.x1, y_bottom))
                except Exception: hits = []
                if hits: base_box = hits[0]
                elif qs_oct_line: base_box = fitz.Rect(*qs_oct_line["bbox"])
            if base_box is not None:
                draw_qs(page, (base_box.x0, base_box.y0, base_box.x1, base_box.y1),
                        (oct_qscodes or "").strip(), dx=qs_dx, font=font_size)

        # MEASURED
        if meas_pos and meas_line:
            m_idx = lines.index(meas_line)
            y0, y1 = meas_line["bbox"][1], meas_line["bbox"][3]
            band_top = max(y0 - 1, y_top)
            band_bottom = min(y_bottom, y0 + 48.0)

            x_left = meas_line["bbox"][0]
            x_right = page.rect.x1

            slots = []; src = None

            if not preserve:
                ann_rects, _ann = collect_red_annots_in_band(page, x_left, x_right, band_top, band_bottom)
                if ann_rects:
                    slots = ann_rects; src = "annots"

            if not slots:
                slots = collect_underscore_slots(lines, m_idx+1, band_top, band_bottom, min_len=3)
                if slots: src = "underlines"

            if not slots:
                slots = number_band_slots(lines, m_idx+1, band_top, band_bottom, pad_x=8.0, pad_y=2.0)
                if slots: src = "numbers"

            if not slots and meas_pos:
                x_start = meas_pos[2] + 6
                x_end   = page.rect.x1 - 10
                height  = max(12.0, (band_bottom - band_top) or 16.0)
                slots = [fitz.Rect(x_start, band_top + 2, x_end, band_top + 2 + height)]
                src = "fallback"

            slots = dedupe_slots(slots)

            # Normaliza valores: 0 → "Pass"
            vals_clean=[]
            for v in med_list:
                s=str(v).strip()
                if not s: continue
                s_dot=re.sub(r'(?<=\d),(?=\d)', '.', s)
                s_num=re.sub(r'[^0-9+.\-]', '', s_dot)
                try:
                    x=float(s_num); vals_clean.append("Pass" if x==0.0 else s_dot)
                except Exception:
                    vals_clean.append(s_dot)

            if src in {"underlines","annots"}:
                slots.sort(key=lambda r: (round(r.y0, 1), r.x0))
                slots = expand_slot_rects(slots, min_h=12.0, pad_top=2.0, pad_bot=6.0)
                vals = vals_clean[:len(slots)]
            else:
                mx = (meas_pos[2] + meas_pos[0]) / 2.0 if meas_pos else x_left + 20
                slots.sort(key=lambda r: abs(((r.x0 + r.x1) / 2.0) - mx))
                slots = expand_slot_rects(slots[:1], min_h=12.0, pad_top=2.0, pad_bot=6.0)
                vals = vals_clean[:1]

            if debug:
                print(f"   ↳ Measured[{src or 'auto'}]: slots={len(slots)} | valores={vals}")

            wrote = 0
            for i, rect in enumerate(slots[:len(vals)]):
                if any(rect_iou(rect, r_prev) > 0.7 for r_prev in written_by_page[pno]):
                    if debug: print("   ↳ [SKIP] slot duplicado, mesma área já preenchida.")
                    continue
                txt = vals[i]
                if txt != "":
                    rect_adj = rect + fitz.Rect(0, 1.2, 0, 0)
                    draw_text_only(page, rect_adj, txt, font=font_size)
                    wrote += 1
                    written_by_page[pno].append(rect)
            if wrote>0: changed=True
        else:
            if debug: print("   ↳ [INFO] Measured não encontrado.")

        if changed: total_filled += 1

    if total_filled == 0:
        print("[AVISO] Nada preenchido. Tente --win 400 e --fuzz 70 com --debug 1.")

    if assinatura_nome and len(doc) > 0:
        add_signature_block_high(doc[-1], assinatura_nome, assinatura_data, debug)

    doc.save(out_pdf)
    print(f"[OK] Salvo: {out_pdf} | matches={total_matches} | preenchidos={total_filled}")

# ---------- CLI ----------
def main():
    ap = argparse.ArgumentParser(description="Preenche QS e Measured no QCI a partir do Excel (0->Pass).")
    ap.add_argument("--excel", required=True)
    ap.add_argument("--qci",   required=True)
    ap.add_argument("--out",   default="QCI_preenchido.pdf")
    ap.add_argument("--fuzz",  type=int, default=75)
    ap.add_argument("--span",  type=int, default=3)
    ap.add_argument("--win",   type=float, default=360.0)
    ap.add_argument("--qs-dx", type=float, default=12.0)
    ap.add_argument("--font",  type=float, default=9.0)
    ap.add_argument("--fill-mode", choices=["repeat","truncate","pad-empty"], default="truncate")
    ap.add_argument("--preserve", type=int, default=1)
    ap.add_argument("--debug", type=int, default=0)
    ap.add_argument("--trace-angle15", action="store_true")
    ap.add_argument("--assinatura-nome", default="")
    ap.add_argument("--assinatura-data", default="")
    ap.add_argument("--cpk-in", default="")
    ap.add_argument("--oct-qscodes", default="510356/03 510357/03")

    # ✅ NOVO: ignora QS se for placeholder genérico (Keyence)
    ap.add_argument("--qs-ignore", default="Importação Keyence",
                    help='Se Ferramenta/QS for esse valor, NÃO escreve QS no PDF (padrão: "Importação Keyence").')

    args = ap.parse_args()

    rows = load_excel_rows(args.excel)
    process_pdf(args.qci, rows, args.out,
                fuzz_threshold=args.fuzz, span=max(1, min(5, args.span)),
                win_height=args.win, qs_dx=args.qs_dx, font_size=args.font,
                fill_mode=args.fill_mode, preserve=bool(args.preserve),
                debug=bool(args.debug), trace_angle15=bool(args.trace_angle15),
                assinatura_nome=args.assinatura_nome, assinatura_data=args.assinatura_data,
                oct_qscodes=args.oct_qscodes,
                qs_ignore=args.qs_ignore)

    # Assinar CPK.pdf (opcional)
    if args.cpk_in and args.assinatura_nome and os.path.exists(args.cpk_in):
        try:
            print(f"[INFO] Assinando CPK: {args.cpk_in}")
            doc_cpk = fitz.open(args.cpk_in)
            if len(doc_cpk) > 0:
                last_page = doc_cpk[-1]
                H = last_page.rect.height
                search_rect = fitz.Rect(0, H * 0.65, last_page.rect.width, H)

                def _find_first(labels):
                    for lab in labels:
                        r = last_page.search_for(lab, clip=search_rect)
                        if r: return r[0]
                    return None

                op_rect = _find_first(["Inspector QC:", "Inspector QC", "Operator:", "Operator"])
                dt_rect = _find_first(["Date:", "Date", "Data:", "Data"])

                if op_rect:
                    op_pos = op_rect.top_right + (10, 0)
                    last_page.insert_text(op_pos, args.assinatura_nome, fontname="helv", fontsize=10, color=(0,0,0))
                else:
                    print("[AVISO] Campo 'Inspector QC/Operator' não encontrado no CPK.")

                if args.assinatura_data and dt_rect:
                    dt_pos = dt_rect.top_right + (10, 0)
                    last_page.insert_text(dt_pos, args.assinatura_data, fontname="helv", fontsize=10, color=(0,0,0))
                elif args.assinatura_data:
                    print("[AVISO] Campo 'Date/Data' não encontrado no CPK.")

                try: doc_cpk.saveIncr()
                except Exception: doc_cpk.save(args.cpk_in)
            doc_cpk.close()
        except Exception as e:
            print(f"[ERRO] Falha ao assinar o arquivo CPK.pdf: {e}")

    # Remove Excel convertido
    try:
        os.remove(args.excel)
        print(f"[OK] Removido arquivo Excel: {args.excel}")
    except Exception as e:
        print(f"[WARN] Não foi possível remover '{args.excel}': {e}")

if __name__ == "__main__":
    main()
