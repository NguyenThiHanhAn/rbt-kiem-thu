"""Vòng phản hồi RBT: sổ rủi ro (Excel) -> danh sách chọn -> pytest -> JUnit -> phản hồi về sổ rủi ro.

    python dong_vong.py --ra ket_qua/L1                         bộ 11 ca gốc, chọn theo ngưỡng
    python dong_vong.py --tap mo_rong --che_do all --ra ...     bộ 23 ca, chạy toàn bộ
    python dong_vong.py --diem RISK-06:I3=3 --ra ...            thử một điểm đã điều chỉnh

Sổ gốc chỉ được đọc. Bản sao có trang phản hồi là đề xuất, cần người phụ trách duyệt trước khi đổi điểm.
Mã thoát: 0 AUTO_OK, 1 REVIEW, 2 BLOCK (chỉ nói về tập tự động, không phải quyết định phát hành)."""
import argparse, hashlib, json, os, platform, re, shutil, subprocess, sys, time, uuid
from datetime import datetime, timezone
from pathlib import Path
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from rbt import select
from junit_check import match

G = Path(__file__).resolve().parent
SO = G.parent / "1_HoSo_KiemThu_RBT" / "RBT_SocialChat_Master.xlsx"
BO = {"goc": ["test_bo_goc.py"], "mo_rong": ["test_bo_goc.py", "test_mo_rong.py"]}
COT = {"P1": 5, "P2": 6, "P3": 7, "I1": 9, "I2": 10, "I3": 11}


def kich_ban(tap):
    """Các ca thật sự có hàm kiểm thử. Nhãn trong sổ chưa đủ để coi một ca là tự động."""
    return {f"TC-{m}" for b in BO[tap] for m in re.findall(r"^def test_tc(\d\d)_", (G / "tests" / b).read_text(encoding="utf-8"), re.M)}


def doc_so(tep, tap, dieu_chinh, nguong):
    wb = openpyxl.load_workbook(tep, data_only=False)
    rr, tc = wb["1_MaTran_RuiRo_RBT"], wb["3_KichBan_TestCases"]
    risks = []
    for r in range(5, rr.max_row + 1):
        ma = rr.cell(r, 1).value
        if ma:
            d = {k: rr.cell(r, c).value for k, c in COT.items()}
            d.update(dieu_chinh.get(ma, {}))
            risks.append({"id": ma, "p": [d["P1"], d["P2"], d["P3"]], "i": [d["I1"], d["I2"], d["I3"]]})
    if set(dieu_chinh) - {r["id"] for r in risks}:
        raise ValueError("Mã rủi ro cần điều chỉnh không có trong sổ")
    co = kich_ban(tap)
    nhan = {tc.cell(r, 1).value for r in range(4, tc.max_row + 1) if tc.cell(r, 9).value == "Auto CI/CD"}
    cases = [{"id": tc.cell(r, 1).value, "risk": tc.cell(r, 2).value,
              "auto": tc.cell(r, 1).value in co}
             for r in range(4, tc.max_row + 1) if tc.cell(r, 1).value]
    return {"threshold": nguong, "risks": risks, "cases": cases,
            "nhan_tu_dong_nhung_thieu_kich_ban": sorted(nhan - co)}


def phan_hoi(plan, chon, kq):
    """Tổng hợp kết quả về từng RISK. Hàm không tự đổi điểm P hoặc I."""
    ra = []
    for r in plan["risks"]:
        ca = [c for c in plan["cases"] if c["risk"] == r["id"]]
        loi = [c["id"] for c in ca if kq.get(c["id"]) in ("fail", "error")]
        dat = [c["id"] for c in ca if kq.get(c["id"]) == "pass"]
        thieu = [c["id"] for c in ca if c["id"] not in loi + dat]
        R = chon["score"][r["id"]]
        if loi:
            de_xuat = "Không hạ điểm; phân tích nguyên nhân, rà lại P và I, chạy lại ca lỗi cùng các ca liên quan"
        elif thieu and R >= plan["threshold"]:
            de_xuat = "Giữ điểm; ghi nhận khoảng trống kiểm thử và bổ sung kết quả cho ca chưa chạy"
        elif thieu:
            de_xuat = "Giữ điểm; theo dõi theo lịch hồi quy định kỳ"
        else:
            de_xuat = "Có thể đưa ra xem xét ở kỳ đánh giá sau; kết quả đạt chưa đủ để tự động hạ điểm"
        ra.append({"risk": r["id"], "R": R, "dat": dat, "khong_dat": loi, "chua_co_ket_qua": thieu, "de_xuat": de_xuat})
    return ra


def ghi_so(tep, dich, ph, mf):
    shutil.copy2(tep, dich)
    wb = openpyxl.load_workbook(dich)
    ws = wb.create_sheet("6_PhanHoi_VongLap")
    ws.append([f"PHẢN HỒI TỪ LƯỢT CHẠY {mf['run_id']} (ĐỀ XUẤT, CHỜ DUYỆT)"])
    ws.append([f"Sổ nguồn SHA-256: {mf['so_rui_ro_sha256'][:16]}… | Phiên bản giao diện: {mf['sut_commit'][:7]} | "
               f"Chế độ: {mf['che_do']} | Kết quả tập tự động: {mf['trang_thai']}"])
    ws.append(["Mã Rủi ro", "Điểm R", "Ca đạt", "Ca không đạt", "Ca chưa có kết quả", "Đề xuất", "Người duyệt", "Quyết định", "Ngày duyệt"])
    for x in ph:
        ws.append([x["risk"], x["R"], ", ".join(x["dat"]), ", ".join(x["khong_dat"]), ", ".join(x["chua_co_ket_qua"]), x["de_xuat"]])
    ws["A1"].font = Font(bold=True, size=13)
    for c in ws[3]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3864")
    for cot, rong in zip("ABCDEFGHI", (11, 9, 26, 20, 28, 58, 18, 18, 14)):
        ws.column_dimensions[cot].width = rong
    for h in ws.iter_rows(min_row=3):
        for c in h:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    wb.save(dich)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--so", type=Path, default=SO)
    a.add_argument("--tap", choices=["goc", "mo_rong"], default="goc")
    a.add_argument("--che_do", choices=["select", "all"], default="select")
    a.add_argument("--nguong", type=int, default=10)
    a.add_argument("--diem", action="append", default=[], help="ví dụ RISK-06:I3=3")
    a.add_argument("--sut_commit", default=os.getenv("SUT_COMMIT", "chua-khai-bao"))
    a.add_argument("--ra", type=Path, required=True)
    v = a.parse_args()
    moc = [time.perf_counter()]
    if v.ra.exists() and any(v.ra.iterdir()):
        sys.exit(f"Thư mục {v.ra} đã có dữ liệu; chọn tên khác để không ghi đè")
    v.ra.mkdir(parents=True, exist_ok=True)
    ra = v.ra.resolve()
    dc = {}
    for x in v.diem:
        m = re.fullmatch(r"(RISK-\d\d):([PI][123])=([1-5])", x) or sys.exit(f"Sai cú pháp: {x}")
        dc.setdefault(m[1], {})[m[2]] = int(m[3])
    ghi = lambda ten, d: (ra / ten).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")

    plan = doc_so(v.so, v.tap, dc, v.nguong)
    chon = select(plan, v.che_do)
    ghi("plan.json", plan); ghi("selection.json", chon)
    moc.append(time.perf_counter())

    env = dict(os.environ, RBT_OUT=str(ra), PYTHONPATH=str(G), PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run([sys.executable, "-m", "pytest", "-c", str(G / "pytest.ini"), "--rootdir", str(G), "-p", "rbt_plugin",
                        *[str(G / "tests" / b) for b in BO[v.tap]], "-v", "--tb=line", "--junitxml=run.xml"],
                       cwd=ra, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (ra / "pytest.log").write_text(r.stdout + r.stderr, encoding="utf-8")
    moc.append(time.perf_counter())

    try:
        kq = match(chon["ids"], (ra / "run.xml").read_bytes())
    except OSError:
        kq = {"auto_status": "REVIEW", "why": "không có tệp JUnit", "outcomes": {}}
    if r.returncode not in (0, 1) and kq["auto_status"] == "AUTO_OK":
        kq["auto_status"] = "REVIEW"
    ph = phan_hoi(plan, chon, kq["outcomes"])
    mf = {"run_id": uuid.uuid4().hex[:12], "thoi_diem_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
          "noi_chay": "GitHub Actions" if os.getenv("GITHUB_ACTIONS") else "máy cục bộ",
          "github_run_id": os.getenv("GITHUB_RUN_ID"), "he_dieu_hanh": platform.platform(), "python": platform.python_version(),
          "so_rui_ro": v.so.name, "so_rui_ro_sha256": hashlib.sha256(v.so.read_bytes()).hexdigest(),
          "sut_commit": v.sut_commit, "dich_vu_phia_sau": "thay thế trong trình duyệt",
          "tap": v.tap, "che_do": v.che_do, "nguong": v.nguong, "diem_dieu_chinh_thu": dc,
          "nhan_tu_dong_nhung_thieu_kich_ban": plan["nhan_tu_dong_nhung_thieu_kich_ban"],
          "so_ca_chon": len(chon["ids"]), "ca_uu_tien_con_thu_cong": chon["pending"],
          "dat": sum(x == "pass" for x in kq["outcomes"].values()), "khong_dat": [k for k, x in kq["outcomes"].items() if x != "pass"],
          "trang_thai": kq["auto_status"], "pytest_exit": r.returncode}
    ghi("auto_check.json", kq); ghi("feedback.json", ph)
    ghi_so(v.so, ra / "RBT_Master_phan_hoi.xlsx", ph, mf)
    moc.append(time.perf_counter())
    mf["giay"] = dict(zip(("doc_so_va_chon", "chay_kiem_thu", "doi_chieu_va_phan_hoi"), [round(b - c, 2) for c, b in zip(moc, moc[1:])]))
    ghi("manifest.json", mf)
    print(f"{mf['trang_thai']}: {mf['so_ca_chon']} ca, {mf['dat']} đạt, không đạt {mf['khong_dat']}, {mf['giay']}")
    sys.exit({"AUTO_OK": 0, "REVIEW": 1, "BLOCK": 2}[mf["trang_thai"]])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
