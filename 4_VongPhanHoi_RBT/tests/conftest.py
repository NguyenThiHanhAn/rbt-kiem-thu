"""Môi trường của lượt chạy: giao diện thật, dịch vụ phía sau được thay bằng phản hồi định sẵn.
Phần giả lập HTTP giữ nguyên quy ước của bộ 11 ca gốc; phần STOMP phục vụ các ca hội thoại."""
import os, sys, time
from pathlib import Path
import pytest
from playwright.sync_api import sync_playwright, expect

sys.path.insert(0, str(Path(__file__).parent))
from dich_vu_thay_the import DichVu

expect.set_options(timeout=3000)
RA = Path(os.environ.get("RBT_OUT", Path(__file__).parent / "ket_qua"))


@pytest.fixture(scope="session")
def trinh_duyet():
    RA.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(headless=os.environ.get("HEADED") != "1")
        yield b
        b.close()


@pytest.fixture()
def dich_vu():
    return DichVu()


@pytest.fixture()
def mo_phien(trinh_duyet, dich_vu):
    """Tạo một phiên trình duyệt độc lập cho người dùng đã cho (None là chưa đăng nhập)."""
    ds = []

    def tao(ma=None, **kw):
        ctx = trinh_duyet.new_context(viewport=kw.pop("viewport", {"width": 1280, "height": 800}), **kw)
        pg = ctx.new_page()
        if ma:
            pg.add_init_script(
                "if(!sessionStorage.getItem('_da_nap')){sessionStorage.setItem('_da_nap','1');"
                f"localStorage.setItem('accessToken','tk-{ma}');localStorage.setItem('refreshToken','rf-{ma}')}}")
        # Ghi lại mọi thông báo đã hiện, kể cả thông báo chỉ tồn tại trong thời gian ngắn.
        pg.add_init_script(
            "window._tb=[];new MutationObserver(()=>document.querySelectorAll('.animate-slide-right-to-left,.fixed.top-4.right-4 .rounded-xl')"
            ".forEach(e=>{const t=e.innerText;if(!window._tb.includes(t))window._tb.push(t)}))"
            ".observe(document,{childList:true,subtree:true})")
        dich_vu.gan(pg, ma)
        ds.append(ctx)
        return pg

    yield tao
    for c in ds:
        c.close()


@pytest.fixture()
def page(mo_phien, request):
    pg = mo_phien()
    request.node._page = pg
    return pg


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    rep = (yield).get_result()
    if rep.when == "call" and rep.failed and hasattr(item, "_page"):
        try:
            item._page.screenshot(path=str(RA / f"{item.name.split('[')[0]}.png"))
        except Exception:
            pass
