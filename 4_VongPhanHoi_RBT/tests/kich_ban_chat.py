"""Khảo sát thêm luồng hội thoại trên giao diện thật với dịch vụ STOMP thay thế.
Không thuộc danh mục 30 ca. Mỗi kịch bản trả về các quan sát, không quy thành lỗi đã xác nhận.
Chạy: python -m pytest tests/kich_ban_chat.py"""
import json, os
from pathlib import Path
from playwright.sync_api import expect
from test_mo_rong import mo_chat, gui, tin, cho

RA = Path(os.environ.get("RBT_OUT", "."))


def ghi(ten, qs):
    (RA / f"chat_{ten}.json").write_text(json.dumps(qs, ensure_ascii=False, indent=2), encoding="utf-8")


def test_kb1_giao_nhan_va_lich_su(mo_phien, dich_vu):
    a, b = mo_chat(mo_phien, dich_vu, "A", "B")
    for ai, chu in [(a, "a1"), (b, "b1"), (a, "a2"), (b, "b2")]:
        gui(ai, chu)
        expect(tin(a, chu)).to_have_count(1); expect(tin(b, chu)).to_have_count(1)
    doc = lambda p: p.locator("main p").all_inner_texts()
    truoc = [doc(a), doc(b)]
    a.reload(); b.reload()
    expect(tin(a, "b2")).to_have_count(1); expect(tin(b, "b2")).to_have_count(1)
    ghi("kb1", {"truoc_tai_lai": truoc, "sau_tai_lai": [doc(a), doc(b)]})
    assert truoc == [["a1", "b1", "a2", "b2"]] * 2 == [doc(a), doc(b)]


def test_kb2_thu_hoi_sau_khi_da_nhan(mo_phien, dich_vu):
    a, b = mo_chat(mo_phien, dich_vu, "A", "B")
    gui(a, "tin-thu-hoi")
    expect(tin(b, "tin-thu-hoi")).to_have_count(1)
    a.locator("main .group button").last.click(force=True)
    a.get_by_role("button", name="Thu hồi").click()
    expect(tin(b, "Tin nhắn đã được thu hồi")).to_have_count(1)
    expect(tin(a, "Tin nhắn đã được thu hồi")).to_have_count(1)
    con = tin(b, "tin-thu-hoi").count()
    b.reload()
    expect(tin(b, "Tin nhắn đã được thu hồi")).to_have_count(1)
    ghi("kb2", {"noi_dung_goc_con_o_B": con, "sau_tai_lai": b.locator("main p").all_inner_texts()})
    assert con == 0


def test_kb3_mat_ket_noi_dot_ngot(mo_phien, dich_vu):
    a, b = mo_chat(mo_phien, dich_vu, "A", "B")
    gui(a, "truoc-ngat"); expect(tin(b, "truoc-ngat")).to_have_count(1)
    lan = dich_vu.so_lan_noi["B"]
    dich_vu.ngat("B")
    gui(a, "trong-luc-ngat"); expect(tin(a, "trong-luc-ngat")).to_have_count(1)
    noi_lai = cho(b, lambda: dich_vu.so_lan_noi["B"] > lan, 9000)
    b.wait_for_timeout(1500)
    dk = dich_vu.da_dang_ky("B")
    gui(a, "sau-noi-lai"); expect(tin(a, "sau-noi-lai")).to_have_count(1)
    b.wait_for_timeout(1500)
    dem = lambda: {c: tin(b, c).count() for c in ("truoc-ngat", "trong-luc-ngat", "sau-noi-lai")}
    truoc = dem()
    b.screenshot(path=str(RA / "chat_kb3_truoc_tai_lai.png"))
    b.reload(); expect(tin(b, "sau-noi-lai")).to_have_count(1)
    b.screenshot(path=str(RA / "chat_kb3_sau_tai_lai.png"))
    ghi("kb3", {"kenh_mo_lai": noi_lai, "so_dang_ky_phong_sau_noi_lai": dk, "B_truoc_tai_lai": truoc, "B_sau_tai_lai": dem()})
    assert noi_lai


def test_kb4_gui_gan_dong_thoi(mo_phien, dich_vu):
    a, b = mo_chat(mo_phien, dich_vu, "A", "B")
    for i in range(1, 6):                       # hai bên cùng nhấn Gửi, không chờ nhau hiển thị
        gui(a, f"a-{i}"); gui(b, f"b-{i}")
        for p in (a, b):
            expect(p.get_by_placeholder("Nhập tin nhắn...")).to_have_value("")
    doc = lambda p: p.locator("main p").all_inner_texts()
    cho(a, lambda: len(doc(a)) >= 10 and len(doc(b)) >= 10)
    ra, rb = doc(a), doc(b)
    ghi("kb4", {"A": ra, "B": rb})
    for ds in (ra, rb):
        assert len(ds) == len(set(ds)) == 10
        assert [x for x in ds if x[0] == "a"] == [f"a-{i}" for i in range(1, 6)]
        assert [x for x in ds if x[0] == "b"] == [f"b-{i}" for i in range(1, 6)]
