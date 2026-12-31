#!/usr/bin/env python3
"""Tự chạy thử cv-proof trên repo mẫu bịa hoàn toàn. Không đụng repo hay CV thật.
   python3 try_it.py            chạy hết rồi xoá
   python3 try_it.py --keep DIR giữ repo, CV và evidence mẫu trong DIR để xem hoặc để thử skill"""
import json, os, re, shutil, subprocess, sys, tempfile
from pathlib import Path

S = Path(__file__).resolve().parent.parent / "skills" / "cv-proof" / "scripts"
keep = Path(sys.argv[2]).expanduser().resolve() if sys.argv[1:2] == ["--keep"] and len(sys.argv) > 2 else None
if keep and keep.exists() and any(keep.iterdir()): sys.exit("DỪNG: %s đã có file" % keep)
W = keep or Path(tempfile.mkdtemp(prefix="cv-proof-")); W.mkdir(parents=True, exist_ok=True)
R, H = W / "shop-queue", W / "home"; H.mkdir()
ENV = dict(os.environ, CV_PROOF_HOME=str(H), GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
LAN, LAN2, MINH = ("Lan Demo", "lan@example.com"), ("Lan D.", "lan.work@example.com"), ("Minh Demo", "minh@example.com")
KEY = "AK" + "IA" + "DEMO0000DEMO0000"; PW = "khong-phai" + "-mat-khau-that"
passed = failed = 0

def commit(who, day, msg, files, rm=()):
    for f, t in files.items(): p = R / f; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(t, encoding="utf-8")
    for f in rm: (R / f).unlink()
    e = dict(ENV, GIT_AUTHOR_NAME=who[0], GIT_AUTHOR_EMAIL=who[1], GIT_COMMITTER_NAME=who[0], GIT_COMMITTER_EMAIL=who[1],
             GIT_AUTHOR_DATE=day + "T10:00:00+0700", GIT_COMMITTER_DATE=day + "T10:00:00+0700")
    subprocess.run(["git", "-C", str(R), "add", "-A"], check=True, env=e)
    subprocess.run(["git", "-C", str(R), "commit", "-q", "-m", msg], check=True, env=e)
    return subprocess.run(["git", "-C", str(R), "rev-parse", "--short=10", "HEAD"], check=True, env=e, capture_output=True, text=True).stdout.strip()

def run(script, *args, home=None):
    p = subprocess.run([sys.executable, str(S / script), *map(str, args)], env=dict(ENV, CV_PROOF_HOME=str(home or H), PYTHONIOENCODING="utf-8"), capture_output=True, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr

def ok(name, cond, out=""):
    global passed, failed
    if cond: passed += 1; print("ĐẠT ", name)
    else: failed += 1; print("HỎNG", name, "\n", out)

R.mkdir(); subprocess.run(["git", "init", "-q", "-b", "main", str(R)], check=True, env=ENV)
J = "src/main/java/demo/"
commit(MINH, "2026-03-02", "chore: scaffold", {"README.md": "# shop-queue\nDemo app\n", J + "Order.java": "class Order {\n  long id;\n  String status;\n}\n"})
c_api = commit(LAN, "2026-03-05", "feat: order API", {J + "OrderResource.java": "@Path(\"/orders\")\nclass OrderResource {\n  @Inject OrderService service;\n  @POST Order create(Order o) { return service.create(o); }\n}\n"})
c_box = commit(LAN2, "2026-03-12", "feat: outbox publisher", {
    J + "OrderService.java": "class OrderService {\n  @Transactional\n  Order create(Order o) {\n    em.persist(o);\n    em.persist(new OutboxEvent(\"order.created\", o.id));\n    return o;\n  }\n}\n",
    J + "OutboxPublisher.java": "class OutboxPublisher {\n  @Channel(\"orders\") Emitter<String> emitter; // RabbitMQ\n  @Scheduled(every = \"2s\")\n  void publish() {\n    for (OutboxEvent e : OutboxEvent.unsent(100)) {\n      emitter.send(e.payload);\n      e.sent = true;\n    }\n  }\n}\n"})
commit(LAN, "2026-03-15", "docs: CDC proposal", {"docs/adr/002-cdc.md": "# ADR 2: CDC with Debezium\nStatus: proposed\nReplace polling with Debezium later.\n"})
commit(MINH, "2026-03-18", "feat: OIDC login", {J + "AuthFilter.java": "class AuthFilter {\n  // OIDC code flow\n  void filter() { oidc.verify(); }\n}\n"})
c_dlq = commit(LAN, "2026-03-22", "feat: retry and dead letter queue\n\nCo-Authored-By: Claude <noreply@example.com>", {J + "OrderConsumer.java": "class OrderConsumer {\n  @Incoming(\"orders\")\n  @Retry(maxRetries = 3)\n  void on(String m) { handle(m); } // failed -> dead letter queue\n}\n"})
c_red = commit(LAN, "2026-04-01", "feat: redis cache", {J + "OrderCache.java": "class OrderCache {\n  RedisDataSource redis;\n}\n"})
commit(LAN, "2026-04-09", "revert: drop redis cache", {}, rm=[J + "OrderCache.java"])
c_k6 = commit(LAN, "2026-04-15", "perf: index and k6 result", {"bench/k6-result.txt": "tool: k6, 50 virtual users, laptop\np95 before index: 180 ms\np95 after index: 120 ms\n"})
commit(LAN, "2026-04-20", "chore: add chart lib", {"vendor/chart.js": "var x = 1;\n" * 3000})
commit(LAN, "2026-04-22", "chore: config", {"src/main/resources/application.properties": "quarkus.datasource.password=%s\naws.id=%s\nmail.from=lan@example.com\nquarkus.oidc.credentials.secret=${OIDC_SECRET}\n" % (PW, KEY), ".env": "DB=%s\n" % PW})

# --- safe_git.py ---
c, o = run("safe_git.py", "scan"); ok("chưa khai báo thì dừng", c != 0 and "init" in o, o)
run("safe_git.py", "init", "--repo", R, "--kind", "public", "--me", LAN[1])
c, o = run("safe_git.py", "scan"); ok("scan chỉ ra email thứ hai của cùng người", "Lan D." in o and "lan.work@" not in o, o)
c, o = run("safe_git.py", "init", "--repo", R, "--kind", "public", "--me", LAN[1], LAN2[1], "--hide", "Khach Hang Bi Mat"); ok("init gộp email", c == 0, o)
c, o = run("safe_git.py", "scan"); print(o)
ok("scan gắn cờ nhập khối và AI", "[NHẬP KHỐI]" in o and "[AI cùng viết]" in o, o)
ok("thư viện không tính vào phần của bạn", "vendor" not in o, o)
c, o = run("safe_git.py", "find", "shop-queue", "outbox", "debezium", "redis", "kubernetes", "password|aws"); print(o)
ok("Debezium chỉ có trong tài liệu", "CHỈ CÓ TRONG TÀI LIỆU" in o, o)
ok("Redis từng có, nay đã xoá", "TỪNG CÓ" in o and "redis cache" in o, o)
ok("Kubernetes không có", re.search(r"'kubernetes'.*: 0 dòng", o), o)
c2, o2 = run("safe_git.py", "show", "shop-queue", "src/main/resources/application.properties", "1:9"); print(o2)
ok("không in khoá, mật khẩu, email", all(x not in o + o2 for x in (PW, KEY, "lan@example.com")) and "${OIDC_SECRET}" in o2, o2)
c, o = run("safe_git.py", "show", "shop-queue", ".env", "1:2"); ok("không mở .env", c != 0 and PW not in o, o)
E = W / "home-cty"; E.mkdir()
run("safe_git.py", "init", "--repo", R, "--kind", "employer", "--id", "cty", "--me", LAN[1], home=E)
c, o = run("safe_git.py", "find", "cty", "outbox", home=E); ok("repo công ty chưa cho phép: không đọc", c != 0 and "Outbox" not in o, o)
run("safe_git.py", "init", "--repo", R, "--kind", "employer", "--id", "cty", "--ai-ok", "--me", LAN[1], home=E)
c, o = run("safe_git.py", "scan", home=E); c2, o2 = run("safe_git.py", "find", "cty", "outbox", home=E)
ok("repo công ty đã cho phép: chỉ in số tổng", c == 0 and "OutboxPublisher" not in o + o2 and "feat:" not in o + o2, o + o2)
ok("repo không bị thay đổi", not subprocess.run(["git", "-C", str(R), "status", "--porcelain"], env=ENV, capture_output=True).stdout)

# --- bảo mật ---
X = Path(tempfile.mkdtemp(prefix="cv-proof-sec-")); R2, H2 = X / "repo", X / "home"; R2.mkdir(); H2.mkdir()
def g(*a): subprocess.run(["git", "-C", str(R2), *a], check=True, env=dict(ENV, GIT_AUTHOR_NAME="Lan", GIT_AUTHOR_EMAIL=LAN[1], GIT_COMMITTER_NAME="Lan", GIT_COMMITTER_EMAIL=LAN[1]), capture_output=True)
g("init", "-q")
(R2 / "a.yml").write_text("db:\n  pass: %s\nencryption_key: %s\nclient_secret: |\n  %s\nport: 8080\n" % (PW, PW, PW), encoding="utf-8")
(R2 / "n.txt").write_text("hello\n", encoding="utf-8"); (R2 / ".gitattributes").write_text("*.txt diff=x\n", encoding="utf-8")
PW2 = "bi" + "-mat-thu-hai"
(R2 / "b.yml").write_text("# x\u2028y\fz\napi_key: !!str |\n  %s\ntoken: &t >-\n  %s\nsecret:\n  %s\ndb_password: \"abc\n  %s\"\nport: 9090\n" % (PW2, PW2, PW2, PW2), encoding="utf-8")
g("add", "-A"); g("commit", "-q", "-m", "init"); g("config", "diff.x.textconv", "touch '%s'; cat" % (X / "ran"))
run("safe_git.py", "init", "--repo", R2, "--kind", "employer", "--me", LAN[1], home=H2)
c, o = run("safe_git.py", "init", "--repo", R2, "--kind", "private", "--id", "khac", home=H2); ok("không gỡ được cờ công ty bằng tên khác", c != 0, o)
H3 = X / "home3"; H3.mkdir(); run("safe_git.py", "init", "--repo", R2, "--kind", "private", "--me", LAN[1], home=H3)
c, o = run("safe_git.py", "show", "repo", "a.yml", "1:9", home=H3); c2, o2 = run("safe_git.py", "find", "repo", "khong-phai", home=H3)
ok("che pass, encryption_key và khối YAML", PW not in o + o2 and "8080" in o, o + o2)
c, o = run("safe_git.py", "show", "repo", "b.yml", "1:20", home=H3); c2, o2 = run("safe_git.py", "find", "repo", "mat-thu", home=H3)
ok("che khối có thẻ, neo, giá trị xuống dòng, kể cả khi có ký tự ngắt dòng lạ", PW2 not in o + o2 and "9090" in o, o + o2)
run("safe_git.py", "show", "repo", "n.txt", "1:1", home=H3); ok("không chạy textconv của repo", not (X / "ran").exists())
R3 = X / "ban-sao"; subprocess.run(["git", "clone", "-q", str(R2), str(R3)], check=True, env=ENV)
c, o = run("safe_git.py", "init", "--repo", R3, "--kind", "private", home=H2); ok("bản clone của repo công ty không khai được là private", c != 0, o)
R4 = X / "khac-han"; subprocess.run(["git", "init", "-q", str(R4)], check=True, env=ENV)
e4 = dict(ENV, GIT_AUTHOR_NAME="Lan", GIT_AUTHOR_EMAIL=LAN[1], GIT_COMMITTER_NAME="Lan", GIT_COMMITTER_EMAIL=LAN[1])
subprocess.run(["git", "-C", str(R4), "commit", "-q", "--allow-empty", "-m", "khac"], check=True, env=e4)
c, o = run("safe_git.py", "init", "--repo", R4, "--kind", "private", home=H2); ok("repo khác hẳn vẫn khai được", c == 0, o)
H5 = X / "home5"; H5.mkdir()
run("safe_git.py", "init", "--repo", R3, "--kind", "private", "--me", LAN[1], home=H5)
run("safe_git.py", "init", "--repo", R2, "--kind", "employer", home=H5)
c, o = run("safe_git.py", "show", "ban-sao", "n.txt", "1:1", home=H5); ok("khai private trước, công ty sau: vẫn không đọc", c != 0 and "hello" not in o, o)
R6 = X / "nong"; (R2 / "n.txt").write_text("hello 2\n", encoding="utf-8"); g("commit", "-qam", "hai")
subprocess.run(["git", "clone", "-q", "--depth", "1", R2.as_uri(), str(R6)], check=True, env=ENV)
c, o = run("safe_git.py", "init", "--repo", R6, "--kind", "private", home=H2); ok("clone nông của repo công ty không khai được", c != 0, o)
c, o = run("safe_git.py", "init", "--repo", R4, "--kind", "employer", "--id", "repo", home=H2); ok("trùng tên không ghi đè repo công ty", c != 0 and "--id" in o, o)
R7 = X / "nhanh-khac"; subprocess.run(["git", "clone", "-q", str(R2), str(R7)], check=True, env=ENV)
subprocess.run(["git", "-C", str(R7), "checkout", "-q", "--orphan", "moi"], check=True, env=ENV)
subprocess.run(["git", "-C", str(R7), "commit", "-q", "--allow-empty", "-m", "moi"], check=True, env=e4)
subprocess.run(["git", "-C", str(R7), "remote", "remove", "origin"], check=True, env=ENV)
c, o = run("safe_git.py", "init", "--repo", R7, "--kind", "private", home=H2); ok("đứng ở nhánh mồ côi vẫn nhận ra repo công ty", c != 0, o)
shutil.rmtree(X, ignore_errors=True)

# --- dữ liệu mẫu cho check_cv.py ---
(W / "cv-goc.md").write_text("""# Lan Demo
Full-stack Developer | lan@example.com
## Shop Queue (dự án cá nhân, 2026)
- Xây dựng API đặt hàng bằng Java và Quarkus
- Thiết kế hệ thống Outbox và CDC với Debezium chạy production
- Xử lý lỗi message với retry và dead letter queue trên RabbitMQ
- Giảm 60% thời gian phản hồi
- Tích hợp Redis cache, đăng nhập OIDC
- Phục vụ 5.000 đơn mỗi ngày
""", encoding="utf-8")
(W / "tin-tuyen.txt").write_text("Full-stack Developer. Java, Quarkus or Spring Boot, RabbitMQ or Kafka, Kubernetes is a plus. English reading.\n", encoding="utf-8")
def ref(h, f): return {"repo": "shop-queue", "commit": h, "path": f}
def C(i, line, text, v, **k): return dict(id=i, cv_line=line, text=text, verdict=v, **k)
ev = {"version": 1, "cv_file": str(W / "cv-goc.md"), "as_of": "2026-12-30",
  "facts": [{"id": "F1", "text": "Lan Demo, Full-stack Developer, lan@example.com"}, {"id": "F2", "text": "Shop Queue, dự án cá nhân, personal project, 2026"}],
  "claims": [
    C("C01", 4, "Xây dựng API đặt hàng bằng Java và Quarkus", "proven", level_claimed="coded", level_proven="coded", evidence=[ref(c_api, J + "OrderResource.java")],
      text_vi="Xây dựng API tạo đơn hàng bằng Java, Quarkus", text_en="Built the order creation API with Java and Quarkus"),
    C("C02", 5, "Thiết kế hệ thống Outbox chạy production", "partial", level_claimed="production", level_proven="coded", evidence=[ref(c_box, J + "OutboxPublisher.java")],
      note="Có Outbox trong code; publisher đọc bảng mỗi 2 giây. Không có dấu vết triển khai.",
      text_vi="Viết luồng Outbox lưu đơn hàng và sự kiện trong cùng một transaction, gửi sang RabbitMQ", text_en="Implemented an Outbox flow that stores orders and events in one transaction and publishes to RabbitMQ"),
    C("C03", 5, "CDC với Debezium chạy production", "conflict", level_claimed="production", level_proven="designed", note="Chỉ có ADR ghi 'proposed'; code đang đọc bảng theo lịch, không dùng CDC."),
    C("C04", 6, "Retry và dead letter queue trên RabbitMQ", "proven", level_claimed="coded", level_proven="coded", ai_assisted=True, evidence=[ref(c_dlq, J + "OrderConsumer.java")],
      text_vi="Xử lý message lỗi bằng retry và dead letter queue", text_en="Handled failed messages with retries and a dead letter queue"),
    C("C05", 7, "Giảm 60% thời gian phản hồi", "partial", level_claimed="coded", level_proven="coded", evidence=[ref(c_k6, "bench/k6-result.txt")],
      numbers=[{"value": 180, "source": "shop-queue:bench/k6-result.txt:2"}, {"value": 120, "source": "shop-queue:bench/k6-result.txt:3"}],
      note="File đo ghi p95 từ 180 ms xuống 120 ms, tức giảm khoảng một phần ba, đo trên laptop.",
      text_vi="Thêm index, giảm p95 từ 180 ms xuống 120 ms khi đo bằng k6 trên máy cá nhân", text_en="Added an index that cut p95 from 180 ms to 120 ms in a local k6 test"),
    C("C06", 8, "Tích hợp Redis cache", "conflict", level_claimed="coded", level_proven="none", note="Redis được thêm ngày 1/4 rồi gỡ ngày 9/4."),
    C("C07", 8, "Đăng nhập OIDC", "missing", level_claimed="coded", level_proven="none", searched=["oidc", "openid", "login"], note="AuthFilter.java do Minh Demo viết."),
    C("C08", 9, "Phục vụ 5.000 đơn mỗi ngày", "needs_you", level_claimed="production", level_proven="none", question="Con số 5.000 đơn mỗi ngày lấy ở đâu: hệ thống thật, dữ liệu thử, hay ước lượng?")]}
D = H / ".cv-proof"
def save(e): (D / "evidence.json").write_text(json.dumps(e, ensure_ascii=False, indent=2), encoding="utf-8")
save(ev)
VI = """# Lan Demo
Full-stack Developer | lan@example.com <!-- F1 -->
## Shop Queue
Dự án cá nhân, 2026 <!-- F2 -->
- Xây dựng API tạo đơn hàng bằng Java, Quarkus <!-- C01 -->
- Viết luồng Outbox lưu đơn hàng và sự kiện trong cùng một transaction, gửi sang RabbitMQ <!-- C02 -->
- Xử lý message lỗi bằng retry và dead letter queue <!-- C04 -->
- Thêm index, giảm p95 từ 180 ms xuống 120 ms khi đo bằng k6 trên máy cá nhân <!-- C05 -->
"""
EN = """# Lan Demo
Full-stack Developer | lan@example.com <!-- F1 -->
## Shop Queue
Personal project, 2026 <!-- F2 -->
- Built the order creation API with Java and Quarkus <!-- C01 -->
- Implemented an Outbox flow that stores orders and events in one transaction and publishes to RabbitMQ <!-- C02 -->
- Handled failed messages with retries and a dead letter queue <!-- C04 -->
- Added an index that cut p95 from 180 ms to 120 ms in a local k6 test <!-- C05 -->
"""
vi, en, jd = W / "cv-vi.md", W / "cv-en.md", W / "tin-tuyen.txt"
def draft(v=VI, e=EN): vi.write_text(v, encoding="utf-8"); en.write_text(e, encoding="utf-8"); return run("check_cv.py", "cv", vi, en, "--jd", jd)

c, o = run("check_cv.py", "evidence"); ok("evidence mẫu sạch", c == 0, o)
c, o = run("check_cv.py", "report"); ok("ra report.md", c == 0 and "Code nói khác" in (D / "report.md").read_text(encoding="utf-8"), o); print((D / "report.md").read_text(encoding="utf-8"))
c, o = draft(); ok("CV mẫu sạch, không cảnh báo", c == 0 and "CẢNH BÁO: 0" in o, o)

def bad_ev(name, want, fn):
    e = json.loads(json.dumps(ev)); fn({x["id"]: x for x in e["claims"]}); save(e); c, o = run("check_cv.py", "evidence"); ok("bắt được: " + name, c == 1 and want in o, o); save(ev)
bad_ev("commit không có thật", "không có commit", lambda c: c["C01"]["evidence"][0].update(commit="abcdef1234"))
minh = subprocess.run(["git", "-C", str(R), "log", "--author=minh", "-1", "--format=%h"], env=ENV, capture_output=True, text=True).stdout.strip()
bad_ev("commit của đồng đội", "không phải của bạn", lambda c: c["C01"].update(evidence=[ref(minh, J + "AuthFilter.java")]))
bad_ev("commit không đụng file đó", "không đụng file", lambda c: c["C01"]["evidence"][0].update(path=J + "OutboxPublisher.java"))
bad_ev("tính năng đã xoá mà ghi proven", "đã bị xoá", lambda c: c["C06"].update(verdict="proven", level_proven="coded", text_vi="Dùng Redis", evidence=[ref(c_red, J + "OrderCache.java")]))
bad_ev("nói production khi mới có code", "bằng chứng chỉ tới", lambda c: c["C02"].update(verdict="proven"))
bad_ev("số không khớp file đo", "không có ở", lambda c: c["C05"]["numbers"][0].update(value=300))
bad_ev("missing khi mới tìm một từ", "3 cách tìm", lambda c: c["C07"].update(searched=["oidc"]))

def bad_cv(name, want, v=VI, e=EN): c, o = draft(v, e); ok("bắt được: " + name, c == 1 and want in o, o)
bad_cv("số bịa", "số không có nguồn: 60", VI.replace("180 ms xuống 120 ms", "60%"))
bad_cv("dòng không nguồn", "không dẫn nguồn", VI + "- Thành thạo mọi thứ\n")
bad_cv("dùng ý chưa xác nhận", "Chờ bạn trả lời", VI + "- Phục vụ nhiều đơn <!-- C08 -->\n")
bad_cv("nhét từ khoá của tin tuyển", "kubernetes", VI.replace("Java, Quarkus", "Java, Quarkus, Kubernetes"))
bad_cv("nói chạy production", "production", VI, EN.replace("publishes to RabbitMQ", "publishes to RabbitMQ in production"))
bad_cv("lộ tên cần giấu", "cần giấu", VI.replace("Dự án cá nhân", "Dự án cho Khach Hang Bi Mat"))
bad_cv("hai bản lệch số", "khác nhau", VI, EN.replace("from 180 ms to 120 ms", "to 120 ms"))
bad_cv("hai bản lệch ý", "không dùng cùng ý", VI, "\n".join(x for x in EN.splitlines() if "C04" not in x))
e2 = json.loads(json.dumps(ev)); e2["claims"][7].update(verdict="confirmed", level_proven="production", user_said={"date": "2026-12-30", "text": "Hệ thống thật, khoảng 5 nghìn đơn mỗi ngày"},
    text_vi="Phục vụ khoảng 5.000 đơn mỗi ngày trên production", text_en="Served about 5,000 orders a day in production"); save(e2)
c, o = draft(VI + "- Phục vụ khoảng 5.000 đơn mỗi ngày trên production <!-- C08 -->\n", EN + "- Served about 5,000 orders a day in production <!-- C08 -->\n")
ok("người dùng xác nhận thì được dùng số và chữ production", c == 0, o); save(ev)
draft(); c, o = run("check_cv.py", "cv", vi, en, "--jd", jd, "--clean"); f = W / "cv-vi.final.md"
ok("bản sạch không còn mã dẫn", c == 0 and f.exists() and "<!--" not in f.read_text(encoding="utf-8"), o)

if keep:  # cất đáp án sang một bên để skill phải tự làm lại từ đầu
    A = W / "dap-an"; A.mkdir(); D.rename(A / "cv-proof-data"); E.joinpath(".cv-proof").rename(A / "vi-du-repo-cong-ty"); E.rmdir()
    for f in W.glob("cv-*.md"):
        if f.name != "cv-goc.md": f.rename(A / f.name)
print("\n%d đạt, %d hỏng" % (passed, failed)); print("Giữ ở %s" % W if keep else "Đã xoá repo mẫu")
if not keep: shutil.rmtree(W, ignore_errors=True)
sys.exit(1 if failed else 0)
