import re
import math
import json
import colorsys
import pandas as pd
import openpyxl
from openpyxl.styles import PatternFill
from vsdx import VisioFile

def run_extraction(
    mode="full",
    file_vsdx_board="",
    file_vsdx_fiber="",
    output_excel="Alokasi_Site.xlsx",
    only_colored_board_insert=True,
    only_colored_internal_fibers=True,
    developer_mode=False,
):
    # Opsi wajib aktif (sesuai spesifikasi standar)
    strip_tm_info = True
    zero_pad_slot = True
    include_same_board_loop = True
    deduplicate_wss_per_direction = True

    logs = []

    def format_board_name(raw_text, strip_tm=True):
        if not raw_text:
            return ""
        compact = "".join(line.strip() for line in raw_text.splitlines() if line.strip())
        compact = compact.replace(" ", "")
        if "TM1:" in compact:
            board_part, tm_part = compact.split("TM1:", 1)
            if strip_tm:
                return board_part
            tm_full = re.sub(r"(TM\d+:)", r" \1", "TM1:" + tm_part).strip()
            return f"{board_part} {tm_full}"
        return compact

    def parse_header_text(raw_text):
        txt = " ".join(line.strip() for line in raw_text.splitlines() if line.strip())
        info = {
            "subrack_type": "",
            "ne_id": "",
            "ne_ip": "",
            "ne_name": "",
            "master_subrack": "",
            "shelf_id": "",
            "subrack_name": "",
        }
        m_type = re.search(r"Subrack Type:\s*(.+?)(?=\s+NE ID/IP/NE Name/Master Subrack Name:|$)", txt)
        if m_type:
            info["subrack_type"] = m_type.group(1).strip()

        m_ne = re.search(r"NE ID/IP/NE Name/Master Subrack Name:\s*(.+?)(?=\s+ID/Subrack Name:|$)", txt)
        if m_ne:
            parts = [p.strip() for p in m_ne.group(1).split("/")]
            if len(parts) >= 1:
                info["ne_id"] = parts[0]
            if len(parts) >= 2:
                info["ne_ip"] = parts[1]
            if len(parts) >= 3:
                info["ne_name"] = parts[2]
            if len(parts) >= 4:
                info["master_subrack"] = parts[3]

        m_sub = re.search(r"ID/Subrack Name:\s*(.+)$", txt)
        if m_sub:
            parts = [p.strip() for p in m_sub.group(1).split("/")]
            if len(parts) >= 1:
                info["shelf_id"] = parts[0]
            if len(parts) >= 2:
                info["subrack_name"] = parts[1]
        return info

    def _parse_rgb(val_str):
        if not val_str:
            return None
        s = str(val_str).strip()
        if s.startswith("#") and len(s) in (7, 9):
            try:
                r = int(s[1:3], 16)
                g = int(s[3:5], 16)
                b = int(s[5:7], 16)
                return (r, g, b)
            except ValueError:
                return None
        m_rgb = re.match(r"RGB\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)", s, re.IGNORECASE)
        if m_rgb:
            return (int(m_rgb.group(1)), int(m_rgb.group(2)), int(m_rgb.group(3)))
        return None

    def _is_chromatic_color(val_str):
        if not val_str:
            return False
        s = str(val_str).strip()
        if s.lower() in ("", "none", "themed", "0", "1", "#000000", "#ffffff"):
            return False
        rgb = _parse_rgb(s)
        if rgb is not None:
            r, g, b = rgb
            return (max(r, g, b) - min(r, g, b)) > 18
        if s.isdigit():
            return int(s) >= 2
        return False

    def generate_hue_color_map(keys):
        """Membagi 360 derajat Hue secara merata untuk setiap key unik."""
        unique_keys = []
        for k in keys:
            if k and k not in unique_keys:
                unique_keys.append(k)
        n = len(unique_keys)
        color_map = {}
        for i, key in enumerate(unique_keys):
            h = (i / max(n, 1)) % 1.0  # Distribusi merata 0..360 derajat
            # Menggunakan HSV: S=0.25, V=1.0 (pastel cerah & lembut)
            r, g, b = colorsys.hsv_to_rgb(h, 0.25, 1.0)
            hex_color = f"{int(r*255):02X}{int(g*255):02X}{int(b*255):02X}"
            color_map[key] = hex_color
        return color_map

    def generate_loc_color_map(rows):
        return generate_hue_color_map([r.get("LOC", "") for r in rows])

    def generate_board_group_color_map(rows):
        return generate_hue_color_map([
            f"{str(r.get('Subrack Name', '')).strip()}||{str(r.get('Shelf', '')).strip()}"
            for r in rows
            if str(r.get("Subrack Name", "")).strip() or str(r.get("Shelf", "")).strip()
        ])

    def get_board_color_status(shape):
        if shape is None:
            return False, ""

        def scan_xml_colors(target_shape, allow_fill=True):
            if target_shape is None:
                return []
            found = []
            cells = getattr(target_shape, "cells", None)
            if cells:
                for cname, tag_prefix in (("LineColor", "Line"), ("Char.Color", "Text"), ("Color", "Text")):
                    if cname in cells:
                        v = getattr(cells[cname], "value", None)
                        if _is_chromatic_color(v):
                            found.append(f"{tag_prefix}:{v}")
                if allow_fill and "FillForegnd" in cells:
                    v = getattr(cells["FillForegnd"], "value", None)
                    if _is_chromatic_color(v):
                        found.append(f"Fill:{v}")

            xml_el = getattr(target_shape, "xml", None)
            if xml_el is not None:
                for cell in xml_el.findall(".//{*}Cell"):
                    n = cell.get("N")
                    v = cell.get("V")
                    if n == "LineColor" and _is_chromatic_color(v):
                        found.append(f"Line:{v}")
                    elif n in ("Color", "Char.Color") and _is_chromatic_color(v):
                        found.append(f"Text:{v}")
                    elif allow_fill and n == "FillForegnd" and _is_chromatic_color(v):
                        found.append(f"Fill:{v}")
            return found

        hits = scan_xml_colors(shape, allow_fill=True)
        if not hits:
            master = getattr(shape, "master_shape", None)
            if master is not None:
                hits = scan_xml_colors(master, allow_fill=False)

        if hits:
            return True, hits[0]
        return False, ""

    def get_bbox(shape):
        x = float(shape.x) if shape.x is not None else 0.0
        y = float(shape.y) if shape.y is not None else 0.0
        w = float(shape.width) if shape.width is not None else 0.0
        h = float(shape.height) if shape.height is not None else 0.0

        parent = getattr(shape, "parent", None)
        while parent is not None and hasattr(parent, "x") and parent.x is not None:
            px = float(parent.x)
            py = float(parent.y)
            pw = float(parent.width) if getattr(parent, "width", None) is not None else 0.0
            ph = float(parent.height) if getattr(parent, "height", None) is not None else 0.0
            loc_x = pw / 2.0
            loc_y = ph / 2.0
            if hasattr(parent, "cells") and parent.cells:
                if "LocPinX" in parent.cells and parent.cells["LocPinX"].value is not None:
                    loc_x = float(parent.cells["LocPinX"].value)
                if "LocPinY" in parent.cells and parent.cells["LocPinY"].value is not None:
                    loc_y = float(parent.cells["LocPinY"].value)
            x = px - loc_x + x
            y = py - loc_y + y
            parent = getattr(parent, "parent", None)

        return x, y, w, h

    def _read_cell_val(shape, cell_name):
        if shape is None:
            return None
        cells = getattr(shape, "cells", None)
        if cells and cell_name in cells:
            val = getattr(cells[cell_name], "value", None)
            if val is not None:
                return str(val).strip()
        xml_el = getattr(shape, "xml", None)
        if xml_el is not None:
            for cell in xml_el.findall(".//{*}Cell"):
                if cell.get("N") == cell_name:
                    v = cell.get("V")
                    if v is not None:
                        return str(v).strip()
        return None

    def get_connector_color_status(shape):
        """Mengecek apakah garis konektor itu sendiri berwarna (non-monokrom)."""
        if shape is None:
            return False, ""
        l_val = _read_cell_val(shape, "LineColor")
        if _is_chromatic_color(l_val):
            return True, f"Line:{l_val}"
        master = getattr(shape, "master_shape", None)
        if master is not None:
            m_val = _read_cell_val(master, "LineColor")
            if _is_chromatic_color(m_val):
                return True, f"Line:{m_val}"
        return False, ""

    def get_connector_arrows(shape):
        b_val = _read_cell_val(shape, "BeginArrow")
        e_val = _read_cell_val(shape, "EndArrow")

        master = getattr(shape, "master_shape", None)
        if (b_val is None or b_val.lower() == "themed") and master is not None:
            m_b = _read_cell_val(master, "BeginArrow")
            if m_b is not None:
                b_val = m_b
        if (e_val is None or e_val.lower() == "themed") and master is not None:
            m_e = _read_cell_val(master, "EndArrow")
            if m_e is not None:
                e_val = m_e

        def is_arrow_active(v):
            if v is None:
                return False
            vl = str(v).strip().lower()
            if vl in ("", "none", "false", "themed"):
                return False
            try:
                return float(vl) > 0.0
            except ValueError:
                return True

        return is_arrow_active(b_val), is_arrow_active(e_val), (b_val or "0"), (e_val or "0")

    def get_line_endpoints(shape):
        bx = getattr(shape, "begin_x", None)
        by = getattr(shape, "begin_y", None)
        ex = getattr(shape, "end_x", None)
        ey = getattr(shape, "end_y", None)

        if None in (bx, by, ex, ey) and hasattr(shape, "cells"):
            cells = shape.cells
            if bx is None and "BeginX" in cells:
                bx = cells["BeginX"].value
            if by is None and "BeginY" in cells:
                by = cells["BeginY"].value
            if ex is None and "EndX" in cells:
                ex = cells["EndX"].value
            if ey is None and "EndY" in cells:
                ey = cells["EndY"].value

        if None in (bx, by, ex, ey):
            return None
        return float(bx), float(by), float(ex), float(ey)

    def point_to_box_dist(px, py, box):
        dx = max(box["x1"] - px, 0.0, px - box["x2"])
        dy = max(box["y1"] - py, 0.0, py - box["y2"])
        return math.hypot(dx, dy)

    def is_point_inside_box(px, py, box, margin=0.0):
        return (
            (box["x1"] - margin <= px <= box["x2"] + margin)
            and (box["y1"] - margin <= py <= box["y2"] + margin)
        )

    def fallback_shelf_from_subcode(sub_code):
        m = re.search(r"_([A-Z])$", str(sub_code).upper())
        if not m:
            return "0"
        letter = m.group(1)
        mapping = {"A": "0", "B": "1", "C": "2", "D": "3", "E": "4", "F": "5"}
        return mapping.get(letter, "0")

    def clean_and_parse_board_tag(raw_text):
        if not raw_text:
            return None
        compact = "".join(raw_text.split())
        # Gunakan [+\-±]+ (tanda minus di-escape \- dan ditambah + agar bisa mencocokkan "+-" sekaligus)
        cleaned = re.sub(
            r"\d+(?:\.\d+)?\s*(?:THz|GHz|MHz|nm)(?:\s*[+\-±]+\s*\d+(?:\.\d+)?\s*(?:THz|GHz|MHz|nm))?",
            "",
            compact,
            flags=re.IGNORECASE,
        )
        m_brd = re.match(r"^([A-Za-z0-9\-]+)\((\d+_[A-Z])(\d{1,2})\)", cleaned, re.IGNORECASE)
        if not m_brd:
            return None

        display_bname = m_brd.group(1)
        sub_code = m_brd.group(2).upper()
        slot_num = int(m_brd.group(3))

        aliases = [display_bname.upper()]
        if display_bname.upper() == "G2SRAPXF":
            aliases.append("SRAPXF")
        elif re.match(r"^G\d+[A-Z0-9]+$", display_bname, re.IGNORECASE):
            aliases.append(re.sub(r"^G\d+", "", display_bname, flags=re.IGNORECASE).upper())

        return {
            "display_bname": display_bname,
            "aliases": aliases,
            "sub_code": sub_code,
            "slot_num": slot_num,
        }

    def normalize_port_label(raw_text):
        if not raw_text:
            return ""
        norm = " ".join(raw_text.split())
        m_wave = re.match(r"^([A-Za-z0-9_/-]+)\s+(1\d{3}|850|1310)(?:nm)?$", norm, re.IGNORECASE)
        if m_wave:
            return m_wave.group(1)
        return "".join(norm.split())

    def is_valid_port_label(text):
        if not text:
            return False
        s = "".join(text.split())
        if not s or s.upper() in ("X", "N/A", "NONE"):
            return False
        if re.fullmatch(r"[+-]?\d+(\.\d+)?", s):
            return False
        if re.fullmatch(r"[+-]?\d+(\.\d+)?\s*dbm?", s, re.IGNORECASE):
            return False
        if re.search(r"\d+\s*km", s, re.IGNORECASE):
            return False
        if re.search(r"\(\d+_[A-Z]\d+\)", s):
            return False
        return True

    def parse_page_info(page_name):
        clean_page = page_name.strip()
        upper_name = clean_page.upper()

        if any(skip in upper_name for skip in ("COVER", "LEGEND", "NOTE", "CONTENT", "INDEX", "HISTORY", "TITLE")):
            return None

        if "PROTECT" in upper_name:
            m_dir = re.search(r"\(To-([^)]+)\)", clean_page, re.IGNORECASE)
            target = m_dir.group(1).strip() if m_dir else clean_page
            return {"kind": "DIR", "loc": f"PROTECTION DIR {target}", "dir_target": target}

        if "WORK" in upper_name:
            m_dir = re.search(r"\(To-([^)]+)\)", clean_page, re.IGNORECASE)
            target = m_dir.group(1).strip() if m_dir else clean_page
            return {"kind": "DIR", "loc": f"WORKING DIR {target}", "dir_target": target}

        if "OMS_GROUP" in upper_name:
            m_dir = re.search(r"\(To-([^)]+)\)", clean_page, re.IGNORECASE)
            target = m_dir.group(1).strip() if m_dir else clean_page
            return {"kind": "DIR", "loc": f"DIR {target}", "dir_target": target}

        if "LOCAL" in upper_name:
            return {"kind": "LOCAL", "loc": clean_page, "dir_target": ""}

        return None

    def get_loc_sort_priority(loc_str):
        u = str(loc_str).strip().upper()
        if u.startswith("WORKING DIR") or u.startswith("PROTECTION DIR") or u.startswith("DIR "):
            return 0
        if u.startswith("LOCAL"):
            return 1
        if u.startswith("WSS"):
            return 2
        return 3

    def stitch_segmented_connectors(segments, board_boxes=None, tol=0.03):
        stitched = []
        used = set()
        n = len(segments)

        def pt_dist(p1, p2):
            return math.hypot(p1[0] - p2[0], p1[1] - p2[1])

        for i in range(n):
            if i in used:
                continue
            used.add(i)
            seg = segments[i]
            chain_ids = [seg["id"]]
            start_pt = (seg["bx"], seg["by"])
            end_pt = (seg["ex"], seg["ey"])
            start_has_arrow = seg.get("has_begin_arrow", False)
            end_has_arrow = seg.get("has_end_arrow", False)
            start_arrow_val = seg.get("begin_arrow", "0")
            end_arrow_val = seg.get("end_arrow", "0")
            start_locked = seg.get("begin_locked", False) or start_has_arrow
            end_locked = seg.get("end_locked", False) or end_has_arrow
            seg_is_colored = seg.get("is_colored", False)

            extended = True
            while extended:
                extended = False
                for j in range(n):
                    if j in used:
                        continue
                    cand = segments[j]
                    c_start = (cand["bx"], cand["by"])
                    c_end = (cand["ex"], cand["ey"])
                    c_start_locked = cand.get("begin_locked", False) or cand.get("has_begin_arrow", False)
                    c_end_locked = cand.get("end_locked", False) or cand.get("has_end_arrow", False)

                    if not end_locked and not c_start_locked and pt_dist(end_pt, c_start) <= tol:
                        end_pt = c_end
                        end_has_arrow = cand.get("has_end_arrow", False)
                        end_arrow_val = cand.get("end_arrow", "0")
                        end_locked = c_end_locked
                        seg_is_colored = seg_is_colored or cand.get("is_colored", False)
                        used.add(j)
                        chain_ids.append(cand["id"])
                        extended = True
                    elif not end_locked and not c_end_locked and pt_dist(end_pt, c_end) <= tol:
                        end_pt = c_start
                        end_has_arrow = cand.get("has_begin_arrow", False)
                        end_arrow_val = cand.get("begin_arrow", "0")
                        end_locked = c_start_locked
                        seg_is_colored = seg_is_colored or cand.get("is_colored", False)
                        used.add(j)
                        chain_ids.append(cand["id"])
                        extended = True
                    elif not start_locked and not c_end_locked and pt_dist(start_pt, c_end) <= tol:
                        start_pt = c_start
                        start_has_arrow = cand.get("has_begin_arrow", False)
                        start_arrow_val = cand.get("begin_arrow", "0")
                        start_locked = c_start_locked
                        seg_is_colored = seg_is_colored or cand.get("is_colored", False)
                        used.add(j)
                        chain_ids.insert(0, cand["id"])
                        extended = True
                    elif not start_locked and not c_start_locked and pt_dist(start_pt, c_start) <= tol:
                        start_pt = c_end
                        start_has_arrow = cand.get("has_end_arrow", False)
                        start_arrow_val = cand.get("end_arrow", "0")
                        start_locked = c_end_locked
                        seg_is_colored = seg_is_colored or cand.get("is_colored", False)
                        used.add(j)
                        chain_ids.insert(0, cand["id"])
                        extended = True

            stitched.append({
                "id": "+".join(str(cid) for cid in chain_ids),
                "bx": start_pt[0],
                "by": start_pt[1],
                "ex": end_pt[0],
                "ey": end_pt[1],
                "has_begin_arrow": start_has_arrow,
                "has_end_arrow": end_has_arrow,
                "begin_arrow": start_arrow_val,
                "end_arrow": end_arrow_val,
                "is_colored": seg_is_colored,
                "text": seg.get("text", ""),
            })

        boxes = list((board_boxes or {}).values())

        def has_board_between_x(x_a, x_b, y_mid):
            lo_x, hi_x = min(x_a, x_b), max(x_a, x_b)
            for b in boxes:
                if b["y1"] - 0.02 <= y_mid <= b["y2"] + 0.02:
                    if not (b["x2"] < lo_x or b["x1"] > hi_x):
                        return True
            return False

        merged = True
        while merged:
            merged = False
            m_len = len(stitched)
            for i in range(m_len):
                a = stitched[i]
                if a is None:
                    continue
                if abs(a["by"] - a["ey"]) > 0.04 or abs(a["ex"] - a["bx"]) < 0.12:
                    continue
                a_left = (a["bx"], a["by"]) if a["bx"] <= a["ex"] else (a["ex"], a["ey"])
                a_right = (a["ex"], a["ey"]) if a["bx"] <= a["ex"] else (a["bx"], a["by"])
                a_left_arr = a["has_begin_arrow"] if a["bx"] <= a["ex"] else a["has_end_arrow"]
                a_right_arr = a["has_end_arrow"] if a["bx"] <= a["ex"] else a["has_begin_arrow"]

                best_j = None
                best_gap = 0.90
                for j in range(m_len):
                    if i == j or stitched[j] is None:
                        continue
                    b = stitched[j]
                    if abs(b["by"] - b["ey"]) > 0.04 or abs(b["ex"] - b["bx"]) < 0.12:
                        continue
                    b_left = (b["bx"], b["by"]) if b["bx"] <= b["ex"] else (b["ex"], b["ey"])
                    b_left_arr = b["has_begin_arrow"] if b["bx"] <= b["ex"] else b["has_end_arrow"]

                    gap_x = b_left[0] - a_right[0]
                    gap_y = abs(b_left[1] - a_right[1])
                    if -0.02 <= gap_x <= best_gap and gap_y <= 0.035 and not a_right_arr and not b_left_arr:
                        if not has_board_between_x(a_right[0], b_left[0], (a_right[1] + b_left[1]) / 2.0):
                            best_gap = gap_x
                            best_j = j

                if best_j is not None:
                    b = stitched[best_j]
                    b_right = (b["ex"], b["ey"]) if b["bx"] <= b["ex"] else (b["bx"], b["by"])
                    b_right_arr = b["has_end_arrow"] if b["bx"] <= b["ex"] else b["has_begin_arrow"]
                    stitched[i] = {
                        "id": f"{a['id']}+{b['id']}",
                        "bx": a_left[0],
                        "by": a_left[1],
                        "ex": b_right[0],
                        "ey": b_right[1],
                        "has_begin_arrow": a_left_arr,
                        "has_end_arrow": b_right_arr,
                        "begin_arrow": "2.0" if a_left_arr else "0",
                        "end_arrow": "2.0" if b_right_arr else "0",
                        "is_colored": a.get("is_colored", False) or b.get("is_colored", False),
                        "text": a.get("text", "") or b.get("text", ""),
                    }
                    stitched[best_j] = None
                    merged = True
                    break

        return [s for s in stitched if s is not None]

    # BAGIAN 1: EKSTRAKSI BOARD INSERT
    board_insert_rows = []
    debug_board_rows = []
    cabinet_slot_lookup = {}
    cabinet_board_lookup = {}
    default_ne_name = ""
    cabinet_site_name = ""

    if mode in ("full", "cabinet") and file_vsdx_board:
        with VisioFile(file_vsdx_board) as vis:
            for page in vis.pages:
                site_name = re.sub(r"_\d+$", "", page.name).strip()
                if site_name and not cabinet_site_name:
                    cabinet_site_name = site_name

                raw_shapes = []
                for s in page.all_shapes:
                    if not s.text or not s.text.strip():
                        continue
                    x, y, w, h = get_bbox(s)
                    is_new_shape, color_tag = get_board_color_status(s)
                    item = {
                        "id": s.ID,
                        "raw_text": s.text,
                        "compact_text": format_board_name(s.text, strip_tm=strip_tm_info),
                        "x": round(x, 4),
                        "y": round(y, 4),
                        "w": round(w, 4),
                        "h": round(h, 4),
                        "is_new": is_new_shape,
                        "color_tag": color_tag,
                    }
                    raw_shapes.append(item)
                    debug_board_rows.append({
                        "Page": page.name,
                        "id": s.ID,
                        "text": item["compact_text"],
                        "x": item["x"],
                        "y": item["y"],
                        "w": item["w"],
                        "h": item["h"],
                        "is_new": item["is_new"],
                        "color_tag": item["color_tag"],
                    })

                headers = []
                for item in raw_shapes:
                    if "Subrack Type:" in item["raw_text"] or "ID/Subrack Name:" in item["raw_text"]:
                        h_info = parse_header_text(item["raw_text"])
                        h_info.update({
                            "id": item["id"],
                            "x": item["x"],
                            "y": item["y"],
                            "w": item["w"],
                            "h": item["h"],
                        })
                        headers.append(h_info)
                headers.sort(key=lambda h: h["y"])

                if not headers:
                    if developer_mode:
                        logs.append(f"[WARNING] Header subrack tidak ditemukan di halaman '{page.name}'")
                    continue

                for idx_h, hdr in enumerate(headers):
                    if hdr["ne_name"] and hdr["ne_name"].startswith("NE_"):
                        default_ne_name = hdr["ne_name"]

                    y_min = headers[idx_h - 1]["y"] + 0.10 if idx_h > 0 else 2.00
                    y_max = hdr["y"] - 0.05
                    x_min = hdr["x"] - (hdr["w"] / 2.0) - 0.05
                    x_max = hdr["x"] + (hdr["w"] / 2.0) + 0.05

                    sub_shapes = [
                        it for it in raw_shapes
                        if it["id"] != hdr["id"]
                        and (y_min <= it["y"] <= y_max)
                        and (x_min <= it["x"] <= x_max)
                    ]

                    slot_rects = []
                    slot_rect_ids = set()
                    for it in sub_shapes:
                        txt = it["compact_text"]
                        if re.fullmatch(r"\d{1,3}", txt) and it["h"] >= 0.20:
                            slot_rects.append({
                                "id": it["id"],
                                "slot_num": int(txt),
                                "x1": it["x"] - it["w"] / 2.0,
                                "x2": it["x"] + it["w"] / 2.0,
                                "y1": it["y"] - it["h"] / 2.0,
                                "y2": it["y"] + it["h"] / 2.0,
                            })
                            slot_rect_ids.add(it["id"])

                    slot_items = {sr["slot_num"]: [] for sr in slot_rects}
                    slot_spans = {}

                    for it in sub_shapes:
                        if it["id"] in slot_rect_ids:
                            continue
                        txt = it["compact_text"]
                        if txt in ("FAN", "PDU") or (it["h"] < 0.20 and re.fullmatch(r"[\d/]+", txt)):
                            continue

                        bx1 = it["x"] - (it["w"] / 2.0) + 0.015
                        bx2 = it["x"] + (it["w"] / 2.0) - 0.015
                        by1 = it["y"] - (it["h"] / 2.0) + 0.015
                        by2 = it["y"] + (it["h"] / 2.0) - 0.015

                        matched = []
                        for sr in slot_rects:
                            overlap_x = min(bx2, sr["x2"]) - max(bx1, sr["x1"])
                            overlap_y = min(by2, sr["y2"]) - max(by1, sr["y1"])
                            if overlap_x > 0.03 and overlap_y > 0.03:
                                matched.append(sr["slot_num"])

                        if matched:
                            matched = sorted(set(matched))
                            primary_slot = matched[0]
                            slot_items[primary_slot].append(it)
                            if len(matched) > 1:
                                slot_spans[primary_slot] = "-".join(str(m) for m in matched)

                    m_code = re.search(r"_(\d+_[A-Z])$", hdr["subrack_name"], re.IGNORECASE)
                    subrack_code = m_code.group(1).upper() if m_code else ""

                    for s_num in sorted(slot_items.keys()):
                        items = slot_items[s_num]
                        if not items:
                            continue

                        items.sort(key=lambda i: i["y"])
                        base_board = ""
                        base_is_new = False
                        mod_t = ""
                        mod_t_is_new = False
                        mod_r = ""
                        mod_r_is_new = False

                        for it in items:
                            t = it["compact_text"]
                            if "(T)" in t:
                                mod_t = t.replace("(T)", "").strip()
                                mod_t_is_new = it["is_new"]
                            elif "(R)" in t:
                                mod_r = t.replace("(R)", "").strip()
                                mod_r_is_new = it["is_new"]
                            else:
                                base_board = t
                                base_is_new = it["is_new"]

                        if not base_board and items:
                            base_board = items[0]["compact_text"].replace("(T)", "").replace("(R)", "").strip()
                            base_is_new = items[0]["is_new"]

                        subrack_val = hdr["ne_id"]
                        shelf_val = hdr["shelf_id"]
                        slot_str = f"{s_num:02d}" if zero_pad_slot else str(s_num)
                        span_note = f"Slot {slot_spans[s_num]}" if s_num in slot_spans else ""

                        if subrack_code:
                            cab_entry = {
                                "ne_name": hdr["ne_name"] or hdr["ne_id"],
                                "shelf_id": shelf_val,
                                "board_name": base_board,
                                "is_new": base_is_new or mod_t_is_new or mod_r_is_new,
                            }
                            cabinet_slot_lookup[(subrack_code, s_num)] = cab_entry
                            cabinet_board_lookup[(subrack_code, s_num, base_board.upper())] = cab_entry

                        entries = [("", base_board, base_is_new)]
                        if mod_t:
                            entries.append(("T", mod_t, mod_t_is_new))
                        if mod_r:
                            entries.append(("R", mod_r, mod_r_is_new))

                        for port_lbl, mat_val, item_is_new in entries:
                            if only_colored_board_insert and not item_is_new:
                                continue

                            alloc_parts = [
                                site_name,
                                f"{subrack_val}_{shelf_val}" if shelf_val != "" else subrack_val,
                                f"Slot {slot_str}",
                                base_board,
                            ]
                            if port_lbl:
                                alloc_parts.append(f"Port {port_lbl}")

                            board_insert_rows.append({
                                "No": len(board_insert_rows) + 1,
                                "Site Name": site_name,
                                "Subrack Name": subrack_val,
                                "Shelf": shelf_val,
                                "Slot": slot_str,
                                "Board": base_board,
                                "Port": port_lbl,
                                "Allocation": " | ".join(alloc_parts),
                                "Material": mat_val,
                                "Remarks": span_note,
                                "NE ID New M12": hdr["ne_id"],
                                "NE IP New M12": hdr["ne_ip"],
                            })

    insert_board_site_name = (
        board_insert_rows[0]["Site Name"] if board_insert_rows else cabinet_site_name
    )

    # BAGIAN 2: EKSTRAKSI INTERNAL FIBERS
    raw_fiber_records = []
    unmatched_conn_rows = []
    seen_wss_keys = set()

    if mode in ("full", "fiber") and file_vsdx_fiber:
        with VisioFile(file_vsdx_fiber) as vis_f:
            for page_idx, page in enumerate(vis_f.pages):
                p_info = parse_page_info(page.name)
                if not p_info:
                    continue

                page_kind = p_info["kind"]
                base_loc_label = p_info["loc"]
                dir_target = p_info["dir_target"]

                board_boxes = {}
                empty_board_boxes = []
                tagged_board_shapes = []
                port_candidates = []
                port_by_id = {}
                raw_connectors = []
                all_shape_coords = {}

                for s in page.all_shapes:
                    x, y, w, h = get_bbox(s)
                    all_shape_coords[s.ID] = (x, y)
                    raw_txt = (s.text or "").strip()
                    compact_txt = "".join(raw_txt.split())

                    endpoints = get_line_endpoints(s)
                    if endpoints is not None:
                        has_b_arr, has_e_arr, b_arr_val, e_arr_val = get_connector_arrows(s)
                        conn_is_colored, _ = get_connector_color_status(s)
                        raw_connectors.append({
                            "id": s.ID,
                            "bx": endpoints[0],
                            "by": endpoints[1],
                            "ex": endpoints[2],
                            "ey": endpoints[3],
                            "has_begin_arrow": has_b_arr,
                            "has_end_arrow": has_e_arr,
                            "begin_arrow": b_arr_val,
                            "end_arrow": e_arr_val,
                            "is_colored": conn_is_colored,
                            "text": compact_txt,
                        })
                        continue

                    is_new_board_shape, color_tag = get_board_color_status(s)

                    if not compact_txt:
                        if (h > w * 1.2 and h >= 0.60) or (w >= 0.50 and h >= 0.25):
                            empty_board_boxes.append({
                                "shape_id": s.ID,
                                "x": x, "y": y, "w": w, "h": h,
                                "x1": x - w / 2.0, "x2": x + w / 2.0,
                                "y1": y - h / 2.0, "y2": y + h / 2.0,
                                "is_new": is_new_board_shape,
                                "color_tag": color_tag,
                            })
                        continue

                    parsed_brd = clean_and_parse_board_tag(raw_txt)
                    if parsed_brd:
                        disp_bname = parsed_brd["display_bname"]
                        sub_code = parsed_brd["sub_code"]
                        slot_num = parsed_brd["slot_num"]

                        cab_info = None
                        for alias in parsed_brd["aliases"]:
                            cab_info = cabinet_board_lookup.get((sub_code, slot_num, alias))
                            if cab_info:
                                break
                        if cab_info is None:
                            cab_info = cabinet_slot_lookup.get((sub_code, slot_num))

                        if cab_info:
                            ne_name = cab_info["ne_name"]
                            shelf_id = cab_info["shelf_id"]
                            if disp_bname.upper() == "G2SRAPXF" or disp_bname.upper().endswith(cab_info["board_name"].upper()):
                                full_bname = disp_bname
                            else:
                                full_bname = cab_info["board_name"]
                        else:
                            ne_name = default_ne_name or "NE_LOCAL"
                            shelf_id = fallback_shelf_from_subcode(sub_code)
                            full_bname = disp_bname

                        board_id_str = f"Shelf{shelf_id}-{slot_num}-{full_bname}"

                        tagged_board_shapes.append({
                            "shape_id": s.ID,
                            "ne_name": ne_name,
                            "board_id": board_id_str,
                            "board_name": full_bname,
                            "x": x, "y": y, "w": w, "h": h,
                            "x1": x - w / 2.0, "x2": x + w / 2.0,
                            "y1": y - h / 2.0, "y2": y + h / 2.0,
                            "is_vertical": h > w,
                            "is_new": is_new_board_shape,
                            "color_tag": color_tag,
                        })
                        continue

                    port_lbl = normalize_port_label(raw_txt)
                    if w < 1.80 and h < 0.55 and is_valid_port_label(port_lbl):
                        p_obj = {
                            "id": s.ID,
                            "label": port_lbl,
                            "x": x,
                            "y": y,
                            "w": w,
                            "h": h,
                            "x1": x - w / 2.0,
                            "x2": x + w / 2.0,
                            "y1": y - h / 2.0,
                            "y2": y + h / 2.0,
                        }
                        port_candidates.append(p_obj)
                        port_by_id[s.ID] = p_obj

                for tbrd in tagged_board_shapes:
                    matched_outer = None
                    for vbox in empty_board_boxes:
                        if vbox["shape_id"] in board_boxes:
                            continue
                        if (vbox["x1"] - 0.08 <= tbrd["x"] <= vbox["x2"] + 0.08) and (
                            vbox["y1"] - 0.14 <= tbrd["y"] <= vbox["y2"] + 0.14
                        ):
                            matched_outer = vbox
                            break

                    if matched_outer is not None:
                        board_boxes[matched_outer["shape_id"]] = {
                            **matched_outer,
                            "ne_name": tbrd["ne_name"],
                            "board_id": tbrd["board_id"],
                            "board_name": tbrd["board_name"],
                            "is_vertical": matched_outer["h"] > matched_outer["w"],
                            "is_new": matched_outer["is_new"] or tbrd["is_new"],
                            "color_tag": matched_outer["color_tag"] or tbrd["color_tag"],
                        }
                    else:
                        board_boxes[tbrd["shape_id"]] = tbrd

                connect_map = {}
                for c in getattr(page, "connects", []):
                    from_id = getattr(c, "from_sheet", None)
                    to_id = getattr(c, "to_sheet", None)
                    from_cell = str(getattr(c, "from_cell", ""))
                    if from_id and to_id and ("Begin" in from_cell or "End" in from_cell):
                        key = "Begin" if "Begin" in from_cell else "End"
                        connect_map[(from_id, key)] = to_id

                for conn in raw_connectors:
                    b_target = connect_map.get((conn["id"], "Begin"))
                    e_target = connect_map.get((conn["id"], "End"))
                    conn["begin_locked"] = (b_target in board_boxes) or (b_target in port_by_id)
                    conn["end_locked"] = (e_target in board_boxes) or (e_target in port_by_id)

                arrowhead_boxes = []
                main_connectors = []
                for conn in raw_connectors:
                    seg_len = math.hypot(conn["ex"] - conn["bx"], conn["ey"] - conn["by"])
                    if seg_len <= 0.11 and not conn["begin_locked"] and not conn["end_locked"]:
                        arrowhead_boxes.append({
                            "cx": (conn["bx"] + conn["ex"]) / 2.0,
                            "cy": (conn["by"] + conn["ey"]) / 2.0,
                        })
                    else:
                        main_connectors.append(conn)

                all_stitched_connectors = stitch_segmented_connectors(
                    main_connectors, board_boxes=board_boxes, tol=0.03
                )

                for s_conn in all_stitched_connectors:
                    for ah in arrowhead_boxes:
                        if math.hypot(s_conn["bx"] - ah["cx"], s_conn["by"] - ah["cy"]) <= 0.08:
                            s_conn["has_begin_arrow"] = True
                        if math.hypot(s_conn["ex"] - ah["cx"], s_conn["ey"] - ah["cy"]) <= 0.08:
                            s_conn["has_end_arrow"] = True

                def match_board_box(px, py, conn_id, end_key, max_dist=0.085):
                    if conn_id is not None and end_key is not None:
                        target_id = connect_map.get((conn_id, end_key))
                        if target_id in board_boxes:
                            return board_boxes[target_id]
                        if target_id in all_shape_coords:
                            tx, ty = all_shape_coords[target_id]
                            for b in board_boxes.values():
                                if point_to_box_dist(tx, ty, b) <= 0.09:
                                    return b

                    best_b = None
                    best_d = max_dist
                    for b in board_boxes.values():
                        d = point_to_box_dist(px, py, b)
                        if d <= best_d:
                            best_d = d
                            best_b = b
                    return best_b

                def get_port_candidates_for_endpoint(px, py, board_box, conn_id=None, end_key=None):
                    direct_hit = None
                    if conn_id is not None and end_key is not None:
                        target_id = connect_map.get((conn_id, end_key))
                        if target_id in port_by_id:
                            p_direct = port_by_id[target_id]
                            in_other = any(
                                ob["shape_id"] != board_box["shape_id"]
                                and is_point_inside_box(p_direct["x"], p_direct["y"], ob, margin=0.0)
                                for ob in board_boxes.values()
                            )
                            if not in_other and (
                                board_box["y1"] - 0.10 <= p_direct["y"] <= board_box["y2"] + 0.10
                            ):
                                direct_hit = p_direct
                        elif target_id in all_shape_coords and target_id not in board_boxes:
                            tx, ty = all_shape_coords[target_id]
                            if board_box["y1"] - 0.10 <= ty <= board_box["y2"] + 0.10:
                                px, py = tx, ty

                    attach_left = px < board_box["x"]
                    attach_right = px >= board_box["x"]

                    y_margin = 0.05 if board_box.get("is_vertical", True) else 0.10
                    y_min_allowed = board_box["y1"] - y_margin
                    y_max_allowed = board_box["y2"] + y_margin
                    x_min_allowed = board_box["x1"] - (0.55 if attach_left else 0.05)
                    x_max_allowed = board_box["x2"] + (0.55 if attach_right else 0.05)

                    scored = []
                    if direct_hit is not None:
                        scored.append((-10.0, direct_hit))

                    for p in port_candidates:
                        if p["id"] in board_boxes:
                            continue
                        if direct_hit is not None and p["id"] == direct_hit["id"]:
                            continue
                        if not (y_min_allowed <= p["y"] <= y_max_allowed):
                            continue
                        if not (x_min_allowed <= p["x"] <= x_max_allowed):
                            continue

                        in_other_board = any(
                            ob["shape_id"] != board_box["shape_id"]
                            and is_point_inside_box(p["x"], p["y"], ob, margin=0.0)
                            for ob in board_boxes.values()
                        )
                        if in_other_board:
                            continue

                        if attach_right and p["x2"] < board_box["x"] - 0.02:
                            continue
                        if attach_left and p["x1"] > board_box["x"] + 0.02:
                            continue

                        box_dx = max(p["x1"] - px, 0.0, px - p["x2"])
                        box_dy = max(p["y1"] - py, 0.0, py - p["y2"])
                        center_dy = abs(p["y"] - py)

                        inside_own_board = is_point_inside_box(p["x"], p["y"], board_box, margin=0.02)
                        outside_penalty = 0.0 if inside_own_board else 0.25
                        far_y_penalty = 0.0 if box_dy <= 0.14 else 0.45

                        if box_dy <= 0.25 and box_dx <= 0.65:
                            score = (
                                (box_dy * 5.0)
                                + (center_dy * 1.5)
                                + (box_dx * 3.5)
                                + outside_penalty
                                + far_y_penalty
                            )
                            scored.append((score, p))

                    scored.sort(key=lambda item: item[0])
                    return scored

                def resolve_connector_ports(src_ep, src_board, snk_ep, snk_board, raw_conn_id):
                    src_cands = get_port_candidates_for_endpoint(
                        src_ep["x"], src_ep["y"], src_board, conn_id=raw_conn_id, end_key=src_ep["end_key"]
                    )
                    snk_cands = get_port_candidates_for_endpoint(
                        snk_ep["x"], snk_ep["y"], snk_board, conn_id=raw_conn_id, end_key=snk_ep["end_key"]
                    )

                    if not src_cands or not snk_cands:
                        return (
                            src_cands[0][1] if src_cands else None,
                            snk_cands[0][1] if snk_cands else None,
                        )

                    best_pair = None
                    best_total_score = float("inf")
                    for s_score, p_src in src_cands[:4]:
                        for k_score, p_snk in snk_cands[:4]:
                            if p_src["id"] == p_snk["id"]:
                                continue
                            total = s_score + k_score
                            if total < best_total_score:
                                best_total_score = total
                                best_pair = (p_src, p_snk)

                    if best_pair is not None:
                        return best_pair
                    return src_cands[0][1], None

                ready_connectors = []
                for s_conn in all_stitched_connectors:
                    raw_id = s_conn["id"] if isinstance(s_conn["id"], int) or "+" not in str(s_conn["id"]) else None
                    b_src = match_board_box(s_conn["bx"], s_conn["by"], raw_id, "Begin", max_dist=0.085)
                    b_snk = match_board_box(s_conn["ex"], s_conn["ey"], raw_id, "End", max_dist=0.085)
                    if b_src and b_snk:
                        ready_connectors.append(s_conn)
                    else:
                        unmatched_conn_rows.append({
                            "Page": page.name,
                            "Conn_ID": str(s_conn["id"]),
                            "bx": round(s_conn["bx"], 3),
                            "by": round(s_conn["by"], 3),
                            "ex": round(s_conn["ex"], 3),
                            "ey": round(s_conn["ey"], 3),
                            "Src_Found": b_src["board_id"] if b_src else "NONE",
                            "Snk_Found": b_snk["board_id"] if b_snk else "NONE",
                        })

                for conn_seq, conn in enumerate(ready_connectors):
                    src_ep = {"x": conn["bx"], "y": conn["by"], "end_key": "Begin"}
                    snk_ep = {"x": conn["ex"], "y": conn["ey"], "end_key": "End"}

                    swapped = False
                    if conn.get("has_begin_arrow") and not conn.get("has_end_arrow"):
                        src_ep, snk_ep = snk_ep, src_ep
                        swapped = True

                    raw_conn_id = conn["id"] if isinstance(conn["id"], int) or "+" not in str(conn["id"]) else None

                    src_board = match_board_box(src_ep["x"], src_ep["y"], raw_conn_id, src_ep["end_key"], max_dist=0.085)
                    snk_board = match_board_box(snk_ep["x"], snk_ep["y"], raw_conn_id, snk_ep["end_key"], max_dist=0.085)

                    if not src_board or not snk_board:
                        continue

                    src_is_new = src_board["is_new"]
                    snk_is_new = snk_board["is_new"]
                    conn_is_new = conn.get("is_colored", False)

                    # Dianggap koneksi baru jika salah satu board berwarna ATAU garis konektornya berwarna
                    is_new_connection = src_is_new or snk_is_new or conn_is_new
                    if only_colored_internal_fibers and not is_new_connection:
                        continue

                    is_same_board = (src_board["shape_id"] == snk_board["shape_id"])
                    if is_same_board:
                        if not include_same_board_loop:
                            continue
                        if math.hypot(src_ep["x"] - snk_ep["x"], src_ep["y"] - snk_ep["y"]) < 0.04:
                            continue

                    src_port_obj, snk_port_obj = resolve_connector_ports(
                        src_ep, src_board, snk_ep, snk_board, raw_conn_id
                    )

                    if not src_port_obj or not snk_port_obj:
                        unmatched_conn_rows.append({
                            "Page": page.name,
                            "Conn_ID": str(conn["id"]),
                            "bx": round(src_ep["x"], 3),
                            "by": round(src_ep["y"], 3),
                            "ex": round(snk_ep["x"], 3),
                            "ey": round(snk_ep["y"], 3),
                            "Src_Found": f"{src_board['board_id']} ({src_port_obj['label'] if src_port_obj else 'NO_PORT'})",
                            "Snk_Found": f"{snk_board['board_id']} ({snk_port_obj['label'] if snk_port_obj else 'NO_PORT'})",
                        })
                        continue

                    is_wss_conn = (
                        page_kind == "DIR"
                        and not is_same_board
                        and ("WSMD" in src_board["board_name"].upper())
                        and ("WSMD" in snk_board["board_name"].upper())
                        and (
                            (src_board["is_vertical"] != snk_board["is_vertical"])
                            or str(src_port_obj["label"]).upper().startswith(("AM", "DM"))
                            or str(snk_port_obj["label"]).upper().startswith(("AM", "DM"))
                        )
                    )

                    if is_wss_conn:
                        site_prefix = insert_board_site_name or src_board["ne_name"]
                        loc_label = f"WSS {site_prefix} - {dir_target}" if dir_target else f"WSS {site_prefix}"
                        wss_dedup_key = (
                            src_board["ne_name"],
                            src_board["board_id"],
                            src_port_obj["label"],
                            snk_board["ne_name"],
                            snk_board["board_id"],
                            snk_port_obj["label"],
                            loc_label,
                        )
                        if deduplicate_wss_per_direction and wss_dedup_key in seen_wss_keys:
                            continue
                        seen_wss_keys.add(wss_dedup_key)
                    else:
                        loc_label = base_loc_label

                    # Penentuan Remarks
                    if src_is_new and snk_is_new:
                        rem_val = "CONNECT DURING DAYTIME"
                    elif is_new_connection:
                        # Mencakup: (baru <-> lama) ATAU (lama <-> lama tapi konektornya berwarna)
                        rem_val = "CONNECT DURING MIGRATION"
                    else:
                        rem_val = ""

                    if is_same_board:
                        rem_val = f"Loop ({rem_val})" if rem_val else "Loop"

                    raw_fiber_records.append({
                        "sort_key": (get_loc_sort_priority(loc_label), page_idx, conn_seq),
                        "main": {
                            "No": 0,
                            "Source": src_board["ne_name"],
                            "Source Board": src_board["board_id"],
                            "Source Port": f"({src_port_obj['label']})",
                            "<--->": "<--->",
                            "Sink": snk_board["ne_name"],
                            "Sink Board": snk_board["board_id"],
                            "Sink Port": f"({snk_port_obj['label']})",
                            "LOC": loc_label,
                            "Remarks": rem_val,
                        },
                        "debug": {
                            "Page": page.name,
                            "Conn_ID": str(conn["id"]),
                            "Is_WSS": is_wss_conn,
                            "BeginArrow": conn.get("begin_arrow", "0"),
                            "EndArrow": conn.get("end_arrow", "0"),
                            "Direction_Swapped": swapped,
                            "Src_Board_New": src_is_new,
                            "Snk_Board_New": snk_is_new,
                            "Conn_Is_Colored": conn_is_new,
                        },
                    })

    raw_fiber_records.sort(key=lambda r: r["sort_key"])

    internal_fiber_rows = []
    debug_fiber_rows = []
    for idx_row, rec in enumerate(raw_fiber_records, start=1):
        rec["main"]["No"] = idx_row
        internal_fiber_rows.append(rec["main"])
        debug_fiber_rows.append({
            **rec["debug"],
            **rec["main"],
        })

    loc_color_map = generate_loc_color_map(internal_fiber_rows)
    board_color_map = generate_board_group_color_map(board_insert_rows)

    # EXPORT KE EXCEL (Sesuai Mode & Developer Option)
    df_board_insert = pd.DataFrame(board_insert_rows)
    df_internal_fibers = pd.DataFrame(internal_fiber_rows)
    df_debug_board = pd.DataFrame(debug_board_rows)
    df_debug_fiber = pd.DataFrame(debug_fiber_rows)
    df_unmatched = pd.DataFrame(unmatched_conn_rows)

    with pd.ExcelWriter(output_excel, engine="openpyxl") as writer:
        if mode in ("full", "cabinet"):
            df_board_insert.to_excel(writer, sheet_name="Board Insert", index=False)
        if mode in ("full", "fiber"):
            df_internal_fibers.to_excel(writer, sheet_name="Internal Fibers", index=False)

        # Sheet debug hanya ditulis jika Developer Option aktif
        if developer_mode:
            if mode in ("full", "cabinet"):
                df_debug_board.to_excel(writer, sheet_name="Debug_Board_Koordinat", index=False)
            if mode in ("full", "fiber"):
                df_debug_fiber.to_excel(writer, sheet_name="Debug_Internal_Fibers", index=False)
                df_unmatched.to_excel(writer, sheet_name="Debug_Unmatched_Connectors", index=False)

    wb = openpyxl.load_workbook(output_excel)

    # Pewarnaan sheet Board Insert berdasarkan Subrack Name + Shelf
    if "Board Insert" in wb.sheetnames:
        ws_b = wb["Board Insert"]
        subrack_col_idx = None
        shelf_col_idx = None
        for col in range(1, ws_b.max_column + 1):
            header_val = str(ws_b.cell(row=1, column=col).value or "").strip()
            if header_val == "Subrack Name":
                subrack_col_idx = col
            elif header_val == "Shelf":
                shelf_col_idx = col

        if subrack_col_idx is not None and shelf_col_idx is not None:
            for row_idx in range(2, ws_b.max_row + 1):
                subrack_val = str(ws_b.cell(row=row_idx, column=subrack_col_idx).value or "").strip()
                shelf_val = str(ws_b.cell(row=row_idx, column=shelf_col_idx).value or "").strip()
                group_key = f"{subrack_val}||{shelf_val}"
                hex_bg = board_color_map.get(group_key)
                if hex_bg:
                    row_fill = PatternFill(
                        start_color=hex_bg, end_color=hex_bg, fill_type="solid"
                    )
                    for col_idx in range(1, ws_b.max_column + 1):
                        ws_b.cell(row=row_idx, column=col_idx).fill = row_fill

    # Pewarnaan sheet Internal Fibers berdasarkan LOC
    if "Internal Fibers" in wb.sheetnames:
        ws = wb["Internal Fibers"]
        ws["C1"] = ""
        ws["D1"] = ""
        ws["G1"] = ""
        ws["H1"] = ""

        # Warnai sel dari kolom A sampai LOC sesuai distribusi Hue
        loc_col_idx = None
        for col in range(1, ws.max_column + 1):
            if str(ws.cell(row=1, column=col).value).strip() == "LOC":
                loc_col_idx = col
                break

        if loc_col_idx is not None:
            fill_end_col = loc_col_idx  # Sampai kolom LOC (kolom I), sebelum Remarks
            for row_idx in range(2, ws.max_row + 1):
                loc_val = str(ws.cell(row=row_idx, column=loc_col_idx).value or "")
                hex_bg = loc_color_map.get(loc_val)
                if hex_bg:
                    row_fill = PatternFill(
                        start_color=hex_bg, end_color=hex_bg, fill_type="solid"
                    )
                    for col_idx in range(1, fill_end_col + 1):
                        ws.cell(row=row_idx, column=col_idx).fill = row_fill

    wb.save(output_excel)

    daytime_cnt = sum(1 for r in internal_fiber_rows if "DAYTIME" in r.get("Remarks", ""))
    migration_cnt = sum(1 for r in internal_fiber_rows if "MIGRATION" in r.get("Remarks", ""))

    return json.dumps({
        "site_name": insert_board_site_name,
        "board_insert": board_insert_rows,
        "internal_fibers": internal_fiber_rows,
        "unmatched": unmatched_conn_rows if developer_mode else [],
        "loc_colors": loc_color_map,
        "board_colors": board_color_map,
        "stats": {
            "board_count": len(board_insert_rows),
            "fiber_count": len(internal_fiber_rows),
            "daytime_count": daytime_cnt,
            "migration_count": migration_cnt,
            "unmatched_count": len(unmatched_conn_rows),
        },
        "logs": logs,
    })
