"""Dịch vụ thay thế cho API Gateway (HTTP) và kênh STOMP. Không phải máy chủ của hệ thống thử nghiệm.
Trạng thái nằm trong bộ nhớ của một ca và mất khi ca kết thúc."""
import json, re

CORS = {"Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
        "Access-Control-Allow-Headers": "*"}
TEN = {"A": "Người thử A", "B": "Người thử B", "u": "Người thử"}


class DichVu:
    def __init__(self):
        self.yeu_cau = []          # (người gửi, phương thức, đường dẫn, thân)
        self.thay = {}             # (phương thức, đuôi đường dẫn) -> hàm trả (mã, dữ liệu)
        self.tin = []              # lịch sử tin của phòng
        self.phong = {"id": "p1", "name": "Phòng thử", "type": "PRIVATE",
                      "participants": [{"id": "B"}, {"id": "A"}]}
        self.ket_noi = {}          # người dùng -> danh sách kênh chat đang mở
        self.so_lan_noi = {}

    # ---- HTTP ----
    def gan(self, page, ma):
        page.route("http://localhost:8080/**", lambda r: self._http(r, ma))
        page.route_web_socket(re.compile(r"ws://localhost:8080/ws-chat"), lambda ws: self._stomp(ws, ma, True))
        page.route_web_socket(re.compile(r"ws://localhost:8080/ws-notification"), lambda ws: self._stomp(ws, ma, False))

    def _http(self, route, ma):
        rq = route.request
        if rq.method == "OPTIONS":
            return route.fulfill(status=204, headers=CORS)
        p = rq.url.split("8080", 1)[1].split("?")[0]
        than = rq.post_data_buffer or b""
        self.yeu_cau.append((ma, rq.method, p, than))
        ham = self.thay.get((rq.method, p))
        code, data = ham(rq) if ham else self._mac_dinh(rq, p, ma, than)
        body = {"data": data} if code < 400 else data
        route.fulfill(status=code, headers=CORS, json=body)

    def _mac_dinh(self, rq, p, ma, than):
        m = rq.method
        if p == "/auth" and m == "POST":
            e = (rq.post_data_json or {}).get("email", "")
            if e == "wrong_user":
                return 400, {"code": 400, "message": "Tài khoản hoặc mật khẩu không chính xác!"}
            if e == "otp_user":
                return 200, {"requireOtp": True}
            return 200, {"accessToken": "tk", "refreshToken": "rf"}
        if p == "/account":
            return 200, {"id": f"acc-{ma or 'u'}", "email": "thu@example.com", "twoFA": False, "roles": [{"role": "ROLE_USER"}]}
        if p.startswith("/conversation/"):
            return 200, self.phong
        if p == "/chat" and m == "POST":
            return 200, self._gui(ma, than)
        if p == "/chat" and m == "DELETE":
            return 200, self._thu_hoi(rq.post_data_json)
        if p.startswith("/chat/"):
            return 200, [dict(t, isMe=t["sender"]["id"] == ma) for t in self.tin]
        if p.startswith("/friend/check"):
            return 200, "FRIEND"
        if p.startswith("/user") and m == "GET":
            i = ma or "u"
            return 200, {"id": i, "fullName": TEN.get(i, i), "avatarUrl": "", "isVerified": False}
        if p == "/post" and m == "POST":
            return 200, {"id": "post-01"}
        return 200, []

    # ---- Hội thoại ----
    def _gui(self, ma, than):
        nd = re.search(rb'name="message"\r\n\r\n(.*?)\r\n--', than, re.S)
        t = {"id": f"m{len(self.tin) + 1}", "message": nd[1].decode() if nd else "", "type": "TEXT", "fileUrls": [],
             "sender": {"id": ma, "fullName": TEN.get(ma, ma)}, "createdDate": "2026-12-24T08:00:00"}
        self.tin.append(t)
        self._phat({"type": "new_message", "message": t})
        return t

    def _thu_hoi(self, d):
        t = next(x for x in self.tin if x["id"] == d["messageId"])
        if d["type"] == "REVOKED":
            t.update(message="Tin nhắn đã được thu hồi", fileUrls=[])
            self._phat({"type": "update_message", "message": t})
        return True

    def _phat(self, goi):
        for ma, ds in self.ket_noi.items():
            dich = f"/user/{ma}/queue/messages/{self.phong['id']}"
            for k in ds:
                for sid, d in k["dang_ky"].items():
                    if d == dich:
                        k["ws"].send(f"MESSAGE\nsubscription:{sid}\nmessage-id:{goi['message']['id']}\n"
                                     f"destination:{d}\ncontent-type:application/json\n\n{json.dumps(goi)}\0")

    def _stomp(self, ws, ma, chat):
        k = {"ws": ws, "dang_ky": {}}
        if chat:
            self.ket_noi.setdefault(ma, []).append(k)
            self.so_lan_noi[ma] = self.so_lan_noi.get(ma, 0) + 1

        def nhan(khung):
            khung = khung if isinstance(khung, str) else khung.decode()
            for f in khung.split("\0"):
                f = f.lstrip("\n")
                if not f:
                    continue
                dau = f.split("\n\n")[0].split("\n")
                h = dict(x.split(":", 1) for x in dau[1:] if ":" in x)
                if dau[0] in ("CONNECT", "STOMP"):
                    ws.send("CONNECTED\nversion:1.2\nheart-beat:0,0\n\n\0")
                elif dau[0] == "SUBSCRIBE":
                    k["dang_ky"][h["id"]] = h["destination"]
                    if h["destination"].endswith("/queue/conversations"):
                        goi = json.dumps({"type": "init_conversations", "conversations": [self.phong]})
                        ws.send(f"MESSAGE\nsubscription:{h['id']}\nmessage-id:c0\ndestination:{h['destination']}\n"
                                f"content-type:application/json\n\n{goi}\0")
                elif dau[0] == "UNSUBSCRIBE":
                    k["dang_ky"].pop(h["id"], None)
                elif dau[0] == "DISCONNECT" and "receipt" in h:
                    ws.send(f"RECEIPT\nreceipt-id:{h['receipt']}\n\n\0")

        ws.on_message(nhan)

    def da_dang_ky(self, ma):
        d = f"/user/{ma}/queue/messages/{self.phong['id']}"
        return sum(d in k["dang_ky"].values() for k in self.ket_noi.get(ma, []))

    def ngat(self, ma):
        """Đóng kênh từ phía máy chủ, không báo trước cho giao diện."""
        for k in self.ket_noi.pop(ma, []):
            k["dang_ky"].clear()
            try:
                k["ws"].close(code=1011, reason="ngat dot ngot")
            except Exception:
                pass
