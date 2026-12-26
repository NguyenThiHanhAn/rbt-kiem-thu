"""
BỘ KỊCH BẢN KIỂM THỬ TỰ ĐỘNG LOW-CODE (PLAYWRIGHT CODEGEN)
Chỉ tập trung vào Nhóm Rủi ro CRITICAL & HIGH theo Ma trận RBT (R >= 10).
Mỗi kịch bản gồm 6 - 12 dòng lệnh trực quan (goto -> fill -> click -> expect).
"""

import os
import pytest
from playwright.sync_api import expect

BASE_URL = os.environ.get("SUT_BASE_URL", "http://localhost:5173").rstrip("/")


# ==============================================================================
# NHÓM 1: RỦI RO MỨC CRITICAL (R >= 16) — XÁC THỰC, TỪ CẤM BÀI VIẾT & RBAC ADMIN
# ==============================================================================

@pytest.mark.critical_risk
def test_tc01_login_empty_fields(page):
    """[TC-01][RISK-01][Critical] Kiểm tra chặn đăng nhập khi bỏ trống Tài khoản và Mật khẩu"""
    page.goto(f"{BASE_URL}/auth")
    page.get_by_role("button", name="Đăng nhập").click()
    expect(page.get_by_text("Vui lòng nhập đầy đủ tài khoản và mật khẩu!")).to_be_visible()


@pytest.mark.critical_risk
def test_tc02_login_invalid_credentials(page):
    """[TC-02][RISK-01][Critical] Kiểm tra thông báo lỗi khi nhập sai Tài khoản hoặc Mật khẩu"""
    page.goto(f"{BASE_URL}/auth")
    page.get_by_placeholder("Tài khoản").fill("wrong_user")
    page.get_by_placeholder("Mật khẩu").fill("WrongPass123")
    page.get_by_role("button", name="Đăng nhập").click()
    expect(page.get_by_text("Tài khoản hoặc mật khẩu không chính xác!")).to_be_visible()


@pytest.mark.critical_risk
@pytest.mark.known_defect_v1
def test_tc03_remember_me_no_plaintext_password_in_localstorage(page):
    """[TC-03][RISK-01][Critical] Kiểm tra 'Nhớ mật khẩu' KHÔNG lưu mật khẩu chữ rõ vào LocalStorage (Bắt sống BUG-01)"""
    page.goto(f"{BASE_URL}/auth")
    page.get_by_placeholder("Tài khoản").fill("hoangnv")
    page.get_by_placeholder("Mật khẩu").fill("SecretPass123")
    page.locator("#rememberMe").check()
    page.get_by_role("button", name="Đăng nhập").click()
    page.wait_for_timeout(400)
    leaked_pwd = page.evaluate("() => localStorage.getItem('rememberedPassword')")
    assert leaked_pwd is None, f"PHÁT HIỆN BUG-01: Mật khẩu gốc '{leaked_pwd}' bị lưu dạng chữ rõ trong LocalStorage!"


@pytest.mark.critical_risk
def test_tc04_otp_boundary_less_than_6_digits(page):
    """[TC-04][RISK-01][Critical] Kiểm tra biên độ dài mã OTP < 6 chữ số (5 số) bị chặn xác thực"""
    page.goto(f"{BASE_URL}/auth")
    page.get_by_placeholder("Tài khoản").fill("otp_user")
    page.get_by_placeholder("Mật khẩu").fill("ValidPass123")
    page.get_by_role("button", name="Đăng nhập").click()
    page.get_by_placeholder("000000").fill("12345")
    page.get_by_role("button", name="Xác nhận").click()
    expect(page.get_by_text("Vui lòng nhập mã OTP đầy đủ (6 số)")).to_be_visible()


@pytest.mark.critical_risk
@pytest.mark.known_defect_v1
def test_tc05_create_post_normal_vietnamese_words_not_blocked(page):
    """[TC-05][RISK-02][Critical] Kiểm tra đăng bài tiếng Việt hợp lệ ('người dùng', 'admin') không bị chặn nhầm từ cấm (Bắt sống BUG-03)"""
    page.goto(f"{BASE_URL}/auth")
    page.evaluate("() => localStorage.setItem('accessToken', 'mock-jwt-access')")
    page.goto(f"{BASE_URL}/")
    page.get_by_role("button", name="Đăng").first.click()
    page.get_by_placeholder("Bạn đang nghĩ gì?").fill("Chào người dùng mới, admin hỗ trợ lựa chọn chủ đề học tập!")
    expect(page.get_by_text("từ ngữ không phù hợp")).not_to_be_visible()


@pytest.mark.critical_risk
def test_tc06_create_post_actual_banned_word_blocked(page):
    """[TC-06][RISK-02][Critical] Kiểm tra bộ lọc chặn chính xác bài viết chứa từ cấm thực sự ('spam')"""
    page.goto(f"{BASE_URL}/auth")
    page.evaluate("() => localStorage.setItem('accessToken', 'mock-jwt-access')")
    page.goto(f"{BASE_URL}/")
    page.get_by_role("button", name="Đăng").first.click()
    page.get_by_placeholder("Bạn đang nghĩ gì?").fill("Nội dung quảng cáo spam trái phép")
    expect(page.get_by_text("từ ngữ không phù hợp")).to_be_visible()


@pytest.mark.critical_risk
def test_tc09_admin_dashboard_rbac_redirect_unauthenticated(page):
    """[TC-09][RISK-04][Critical] Kiểm tra chặn truy cập trái phép URL /dashboard khi chưa xác thực Admin"""
    page.goto(f"{BASE_URL}/dashboard")
    expect(page.get_by_text("Quản Trị Viên")).to_be_visible()


# ==============================================================================
# NHÓM 2: RỦI RO MỨC HIGH (10 <= R <= 15) — ĐĂNG KÝ TÀI KHOẢN & ĐỔI MẬT KHẨU
# ==============================================================================

@pytest.mark.high_risk
def test_tc13_register_weak_password_boundary_7_chars(page):
    """[TC-13][RISK-06][High] Kiểm tra biên dưới độ dài mật khẩu yếu (7 ký tự < 8 ký tự) ở màn Đăng ký"""
    page.goto(f"{BASE_URL}/auth/register")
    page.get_by_placeholder("Nhập Email").fill("sinhvien@gmail.com")
    page.get_by_placeholder("Nhập mật khẩu").fill("Abc1234")
    page.get_by_placeholder("Nhập lại mật khẩu").fill("Abc1234")
    page.get_by_role("button", name="Tiếp tục").click()
    expect(page.get_by_text("Mật khẩu phải có ít nhất 8 ký tự")).to_be_visible()


@pytest.mark.high_risk
def test_tc14_register_confirm_password_mismatch(page):
    """[TC-14][RISK-06][High] Kiểm tra báo lỗi khi Mật khẩu và Nhập lại mật khẩu không khớp"""
    page.goto(f"{BASE_URL}/auth/register")
    page.get_by_placeholder("Nhập Email").fill("sinhvien@gmail.com")
    page.get_by_placeholder("Nhập mật khẩu").fill("ValidPass123")
    page.get_by_placeholder("Nhập lại mật khẩu").fill("Different999")
    page.get_by_role("button", name="Tiếp tục").click()
    expect(page.get_by_text("Mật khẩu và xác nhận mật khẩu không khớp")).to_be_visible()


@pytest.mark.high_risk
@pytest.mark.known_defect_v1
def test_tc15_register_university_email_domain_accepted(page):
    """[TC-15][RISK-06][High] Kiểm tra chấp nhận email tên miền trường đại học hợp lệ '@epu.edu.vn' (Bắt sống BUG-08)"""
    page.goto(f"{BASE_URL}/auth/register")
    page.get_by_placeholder("Nhập Email").fill("hoangnv@epu.edu.vn")
    page.get_by_placeholder("Nhập mật khẩu").fill("ValidPass123")
    page.get_by_placeholder("Nhập lại mật khẩu").fill("ValidPass123")
    page.get_by_role("button", name="Tiếp tục").click()
    expect(page.get_by_placeholder("Nhập họ tên")).to_be_visible(timeout=2500)


@pytest.mark.high_risk
def test_tc17_settings_change_password_strength_validation(page):
    """[TC-17][RISK-07][High] Kiểm tra cảnh báo tức thời và khóa nút Lưu khi nhập mật khẩu mới yếu tại trang Cài đặt"""
    page.goto(f"{BASE_URL}/auth")
    page.evaluate("() => localStorage.setItem('accessToken', 'mock-jwt-access')")
    page.goto(f"{BASE_URL}/settings")
    page.get_by_text("Bảo mật").first.click()
    page.get_by_role("button", name="Đổi mật khẩu").click()
    page.get_by_placeholder("Mật khẩu hiện tại").fill("OldValid123")
    page.get_by_placeholder("Mật khẩu mới").fill("weak")
    expect(page.get_by_text("Mật khẩu phải ít nhất 8 ký tự")).to_be_visible()
    expect(page.get_by_role("button", name="Lưu thay đổi")).to_be_disabled()
