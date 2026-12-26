"""Bộ mở rộng: đưa chín ca ưu tiên cao từng làm thủ công và ba ca mức Low lên mức giao diện.
Các ca này không xác nhận dịch vụ phía sau; phần xác nhận ở dịch vụ tích hợp vẫn giữ riêng."""
import os, re
from datetime import date
from playwright.sync_api import expect

U = os.environ.get("SUT_BASE_URL", "http://localhost:5173").rstrip("/")
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000201"
                    "5e0a2db40000000049454e44ae426082")
TB = "() => window._tb.join('|')"


def cho(pg, dk, ms=3000):
    for _ in range(ms // 50):
        if dk():
            return True
        pg.wait_for_timeout(50)
    return dk()


def mo_chat(mo_phien, dich_vu, *ai):
    ds = []
    for ma in ai:
        pg = mo_phien(ma)
        pg.goto(f"{U}/message/p1")
        expect(pg.get_by_placeholder("Nhập tin nhắn...")).to_be_visible()
        assert cho(pg, lambda: dich_vu.da_dang_ky(ma) >= 1, 6000), f"{ma} chưa đăng ký nhận tin"
        ds.append(pg)
    return ds


def gui(pg, chu):
    pg.get_by_placeholder("Nhập tin nhắn...").fill(chu)
    pg.keyboard.press("Enter")


def tin(pg, chu):
    return pg.locator("main p").filter(has_text=chu)


def mo_tao_bai(mo_phien):
    pg = mo_phien("u")
    pg.goto(f"{U}/")
    pg.get_by_role("button", name="Đăng").first.click()
    expect(pg.get_by_placeholder("Bạn đang nghĩ gì?")).to_be_visible()
    return pg


# ---------------- Critical ----------------
def test_tc07_hoi_thoai_thieu_doi_phuong(mo_phien, dich_vu, request):
    dich_vu.phong["participants"] = []
    dich_vu.tin = [{"id": "m0", "message": "tin-cu", "fileUrls": [], "sender": {"id": "B"}, "createdDate": "2026-12-24T07:00:00"}]
    pg = request.node._page = mo_phien("A")
    pg.goto(f"{U}/message/p1")
    expect(pg.get_by_placeholder("Nhập tin nhắn...")).to_be_visible()
    expect(tin(pg, "tin-cu")).to_be_visible()


def test_tc08_gui_va_nhan_hai_phien(mo_phien, dich_vu, request):
    a, b = mo_chat(mo_phien, dich_vu, "A", "B")
    request.node._page = b
    gui(a, "Xin chào nhóm kiểm thử RBT")
    expect(tin(b, "Xin chào nhóm kiểm thử RBT")).to_have_count(1)
    expect(tin(a, "Xin chào nhóm kiểm thử RBT")).to_have_count(1)
    expect(a.get_by_placeholder("Nhập tin nhắn...")).to_have_value("")
    b.reload()
    expect(tin(b, "Xin chào nhóm kiểm thử RBT")).to_have_count(1)


def test_tc10_tai_khoan_thuong_vao_cong_quan_tri(mo_phien, dich_vu, request):
    pg = request.node._page = mo_phien()
    pg.goto(f"{U}/dashboard/auth")
    pg.get_by_placeholder("admin@example.com").fill("thuong@example.com")
    pg.get_by_placeholder("••••••••").fill("ValidPass123")
    pg.get_by_role("button", name="Đăng nhập").click()
    cho(pg, lambda: "/no-permission" in pg.url or "không có quyền" in pg.evaluate(TB), 4000)
    pg.wait_for_timeout(300)
    assert "Đăng nhập thành công" not in pg.evaluate(TB), "Báo thành công trước khi từ chối quyền"
    assert "không có quyền Quản trị" in pg.evaluate(TB) and pg.url.endswith("/dashboard/auth")


# ---------------- High ----------------
def test_tc11_go_anh_truoc_khi_dang(mo_phien, dich_vu, request):
    pg = request.node._page = mo_tao_bai(mo_phien)
    pg.locator("#img").set_input_files([{"name": f"img{i}.png", "mimeType": "image/png", "buffer": PNG} for i in (1, 2)])
    expect(pg.get_by_alt_text("preview")).to_have_count(2)
    pg.get_by_alt_text("preview").first.locator("xpath=following-sibling::button").click(force=True)
    expect(pg.get_by_alt_text("preview")).to_have_count(1)
    pg.get_by_placeholder("Bạn đang nghĩ gì?").fill("xin chào")
    pg.get_by_role("button", name="Đăng bài viết").click()
    la_bai = lambda: [y for y in dich_vu.yeu_cau if y[1:3] == ("POST", "/post")]
    assert cho(pg, la_bai), "Chưa phát yêu cầu tạo bài"
    ten = [x.decode() for x in re.findall(rb'filename="([^"]+)"', la_bai()[0][3])]
    assert ten == ["img2.png"], f"Tệp trong yêu cầu gửi: {ten}"


def test_tc12_bai_chi_co_anh(mo_phien, request):
    pg = request.node._page = mo_tao_bai(mo_phien)
    nut = pg.locator("button.w-full.py-3")
    expect(nut).to_be_disabled()                               # đối chứng: bài trống
    pg.locator("#img").set_input_files({"name": "a.png", "mimeType": "image/png", "buffer": PNG})
    expect(pg.get_by_alt_text("preview")).to_have_count(1)
    expect(nut).to_be_enabled()


def test_tc16_ngay_sinh_chua_du_tuoi(mo_phien, dich_vu, request):
    pg = request.node._page = mo_phien()
    pg.goto(f"{U}/auth/register")
    pg.get_by_placeholder("Nhập Email").fill("sinhvien@gmail.com")
    pg.get_by_placeholder("Nhập mật khẩu").fill("ValidPass123")
    pg.get_by_placeholder("Nhập lại mật khẩu").fill("ValidPass123")
    pg.get_by_role("button", name="Tiếp tục").click()
    pg.get_by_placeholder("Nhập họ tên").fill("Người thử")
    pg.get_by_placeholder("Nhập địa chỉ").fill("Hà Nội")
    pg.locator("#gender").select_option("OTHER")
    pg.locator("input[type=date]").fill(date.today().isoformat())
    dich_vu.yeu_cau.clear()
    pg.get_by_role("button", name="Hoàn tất").click()
    pg.wait_for_timeout(800)
    gui_ho_so = [y[2] for y in dich_vu.yeu_cau if y[1] == "POST"]
    assert not gui_ho_so, f"Hồ sơ chưa đủ tuổi vẫn được gửi tới {gui_ho_so}"


def test_tc18_mat_khau_moi_trung_cu(mo_phien, dich_vu, request):
    pg = request.node._page = mo_phien("u")
    pg.goto(f"{U}/settings")
    pg.get_by_text("Bảo mật").first.click()
    pg.get_by_role("button", name="Đổi mật khẩu").click()
    pg.get_by_placeholder("Mật khẩu hiện tại").fill("OldValid123")
    pg.get_by_placeholder("Mật khẩu mới").fill("OldValid123")
    xac_nhan = pg.get_by_placeholder("Xác nhận mật khẩu")
    if xac_nhan.count():                                       # điền đủ ô để nút chỉ có thể khóa vì trùng mật khẩu
        xac_nhan.fill("OldValid123")
    expect(pg.get_by_role("button", name="Lưu thay đổi")).to_be_disabled()
    expect(pg.get_by_text("không được trùng với mật khẩu hiện tại")).to_be_visible()


def test_tc19_lam_moi_phien_thanh_cong(mo_phien, dich_vu, request):
    lan = []

    def tai_khoan(rq):
        lan.append(rq.headers.get("authorization"))
        return (401, {"code": 401, "message": "Hết hạn"}) if lan[-1] != "Bearer tk-moi" else (
            200, {"id": "acc-u", "email": "thu@example.com", "roles": [{"role": "ROLE_USER"}]})
    dich_vu.thay[("GET", "/account")] = tai_khoan
    dich_vu.thay[("POST", "/auth/refresh")] = lambda rq: (200, {"accessToken": "tk-moi"})
    pg = request.node._page = mo_phien("u")
    pg.goto(f"{U}/settings")
    expect(pg.get_by_text("Bảo mật").first).to_be_visible()
    assert "/auth" not in pg.url and pg.evaluate("localStorage.getItem('accessToken')") == "tk-moi"


def test_tc20_het_phien_ve_dang_nhap(mo_phien, dich_vu, request):
    """Yêu cầu cần xác thực được kích hoạt bằng thao tác mở một cuộc trò chuyện khi cả hai mã đã hết hạn."""
    pg = request.node._page = mo_phien("A")
    pg.goto(f"{U}/message")
    phong = pg.get_by_text("Phòng thử").first
    expect(phong).to_be_visible()
    het = lambda rq: (401, {"code": 401, "message": "Hết hạn"})
    dich_vu.thay[("GET", "/chat/p1")] = het
    dich_vu.thay[("POST", "/auth/refresh")] = het
    phong.click()
    ve_dang_nhap = cho(pg, lambda: pg.url.endswith("/auth"))
    pg.wait_for_load_state()                                   # đọc bộ nhớ sau khi chuyển trang xong
    assert pg.evaluate("localStorage.getItem('accessToken')") is None, "Thông tin phiên cũ chưa bị xóa"
    assert ve_dang_nhap, f"Đã xóa phiên nhưng vẫn ở {pg.url}"


# ---------------- Low ----------------
def test_tc28_giu_che_do_toi(mo_phien, request):
    pg = request.node._page = mo_phien("u", color_scheme="light")
    pg.goto(f"{U}/settings")
    toi = "document.documentElement.classList.contains('dark')"
    expect(pg.get_by_label("Toggle dark mode")).to_be_visible()
    assert not pg.evaluate(toi)
    pg.get_by_label("Toggle dark mode").click()
    assert cho(pg, lambda: pg.evaluate(toi))
    pg.reload()
    assert pg.evaluate(toi)


def test_tc29_khung_nhin_di_dong(mo_phien, request):
    pg = request.node._page = mo_phien(viewport={"width": 375, "height": 812})
    pg.goto(f"{U}/auth")
    expect(pg.get_by_role("button", name="Đăng nhập")).to_be_visible()
    assert pg.evaluate("document.documentElement.scrollWidth") <= 375


def test_tc30_duong_dan_khong_ton_tai(mo_phien, request):
    pg = request.node._page = mo_phien()
    pg.goto(f"{U}/trang-khong-ton-tai")
    expect(pg.get_by_role("heading", name="404")).to_be_visible()
    expect(pg.locator("a[href='/']").first).to_be_visible()
