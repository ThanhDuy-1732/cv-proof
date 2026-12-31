#!/usr/bin/env python3
"""check_cv.py: cổng soát bằng máy cho cv-proof. LỖI phải bằng 0 mới được giao CV.

  evidence                       soát evidence.json với repo thật
  report                         in bảng kết quả từ evidence.json ra report.md
  cv FILE [FILE] [--jd JD.txt]   soát bản nháp CV (một hoặc hai ngôn ngữ)
     --clean                     nếu LỖI = 0, ghi thêm bản sạch *.final.md đã bỏ mã nguồn dẫn
Máy chỉ soát mã dẫn, commit, con số, từ cần giấu và từ khoá chèn thêm. Câu có đúng nghĩa không thì phải đọc.
"""
import argparse, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import safe_git as sg

BASE = sg.HOME / ".cv-proof"
VERDICT = {"proven": "Có bằng chứng", "partial": "Đúng một phần", "confirmed": "Bạn xác nhận", "needs_you": "Chờ bạn trả lời",
           "missing": "Không thấy bằng chứng", "conflict": "Code nói khác"}
USABLE = {"proven", "partial", "confirmed"}
LEVEL = ["none", "designed", "coded", "deployed", "production"]
VAGUE = re.compile(r"gấp đôi|một nửa|hàng (?:chục|trăm|nghìn|ngàn|triệu)|đáng kể|vượt trội|\b(?:doubled|tripled|halved|half|dozens|hundreds|thousands|millions|significantly|dramatically)\b", re.I)
PROD = re.compile(r"\bproduction\b|\bin prod\b|chạy thật|người dùng thật|khách hàng thật|\blive (?:system|users|traffic)\b|\breal users\b", re.I)
LEAD = re.compile(r"\b(?:designed|architected|led|owned|spearheaded)\b|thiết kế|dẫn dắt|chủ trì|phụ trách chính", re.I)
TAG = re.compile(r"\s*<!--\s*((?:[CF]\d+[ ,]*)+)-->\s*$")
errs, warns = [], []

def nums(text, source=False):
    out = set()
    for m in re.finditer(r"(?<![A-Za-z\d.,])(\d{1,3}(?:[.,]\d{3})+(?!\d)|\d+(?:[.,]\d+)?)\s*(nghìn|ngàn|thousand|triệu|million|k\b|tr\b)?", text, re.I):
        raw, unit = m.group(1), (m.group(2) or "").lower()
        v = float(re.sub(r"[.,]", "", raw)) if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", raw) else float(raw.replace(",", "."))
        big = v * (1000 if unit in ("nghìn", "ngàn", "thousand", "k") else 1e6 if unit else 1)
        out.add(big)
        if source: out.add(v)
    return out
def show(s): return ", ".join("%g" % x for x in sorted(s))

def load():
    f = BASE / "evidence.json"
    if not f.exists(): sg.die("chưa có %s" % f)
    src, _ = sg.load(); return json.loads(f.read_text(encoding="utf-8")), src

def allowed(c):
    """Con số được phép dùng: có trong lời người dùng, hoặc có thật ở dòng được dẫn (đã kiểm ở bước evidence)."""
    s = nums((c.get("user_said") or {}).get("text", ""), True)
    for n in c.get("numbers", []): s |= nums(str(n["value"]), True)
    return s

def evidence(quiet=False):
    ev, src = load(); me = set(src["me"]); repos = {r["id"]: r for r in src["repos"]}; seen = set()
    for c in ev["claims"]:
        i, v = c.get("id", "?"), c.get("verdict"); E = lambda m: errs.append("%s: %s" % (i, m))
        if i in seen or not re.fullmatch(r"C\d+", i): E("mã trùng hoặc sai dạng C01")
        seen.add(i)
        if v not in VERDICT: E("verdict '%s' lạ" % v); continue
        lc, lp = c.get("level_claimed", "coded"), c.get("level_proven", "none")
        if lc not in LEVEL or lp not in LEVEL: E("level phải là một trong %s" % LEVEL); continue
        said = (c.get("user_said") or {}).get("text", "").strip()
        if v == "proven" and not c.get("evidence"): E("proven mà không dẫn commit nào")
        if v == "proven" and LEVEL.index(lc) > LEVEL.index(lp): E("CV nói '%s' nhưng bằng chứng chỉ tới '%s': đổi sang partial hoặc hỏi người dùng" % (lc, lp))
        if v == "partial" and not (c.get("evidence") or said): E("partial mà không có commit hay lời người dùng")
        if v == "confirmed" and not said: E("confirmed mà không ghi lời người dùng (user_said)")
        if lp == "production" and not said: E("git không cho thấy đã chạy production: cần lời người dùng")
        if v == "needs_you" and not c.get("question"): E("needs_you mà chưa có câu hỏi")
        if v == "missing" and len(c.get("searched", [])) < 3: E("missing phải thử ít nhất 3 cách tìm (searched)")
        if v == "conflict" and not c.get("note"): E("conflict phải ghi code nói gì (note)")
        if v in USABLE and not (c.get("text_vi") or c.get("text_en")): E("thiếu câu viết lại text_vi hoặc text_en")
        for e in c.get("evidence", []):
            r = repos.get(e.get("repo"))
            if not r: E("repo '%s' chưa khai báo" % e.get("repo")); continue
            if r["kind"] == "employer": E("không dẫn commit hay file của repo công ty: dùng confirmed"); continue
            h, f = e.get("commit", ""), e.get("path", "")
            if not re.fullmatch(r"[0-9a-f]{7,40}", h): E("mã commit '%s' sai dạng" % h); continue
            who = sg.git(r["path"], "log", "-1", "--format=%aE", h, ok=(0, 128)).strip().lower()
            if not who: E("không có commit %s trong %s" % (h, r["id"])); continue
            if who not in me: E("commit %s không phải của bạn" % h)
            if f not in sg.git(r["path"], "show", "--format=", "--name-only", "--no-renames", h).splitlines(): E("commit %s không đụng file %s" % (h, f))
            if v == "proven" and not sg.git(r["path"], "ls-tree", "HEAD", "--", f).strip(): E("%s đã bị xoá khỏi code hiện tại, không ghi proven" % f)
            if v == "proven" and lc != "designed" and all(sg.DOC.search(x.get("path", "")) for x in c["evidence"]): E("chỉ dẫn tài liệu, chưa có code")
        for n in c.get("numbers", []):
            m = re.fullmatch(r"([^:]+):(.+):(\d+)", n.get("source", "")); r = repos.get(m.group(1)) if m else None
            if not r or r["kind"] == "employer": E("nguồn của số %s phải dạng repo:file:dòng" % n.get("value")); continue
            body = sg.git(r["path"], "show", "HEAD:" + m.group(2), ok=(0, 128)).splitlines(); k = int(m.group(3))
            if not (0 < k <= len(body)) or not nums(str(n["value"])) <= nums(body[k - 1], True): E("số %s không có ở %s" % (n["value"], n["source"]))
        for key in ("text_vi", "text_en"):
            extra = nums(c.get(key, "")) - allowed(c)
            if extra and v in USABLE: E("%s có số không nguồn: %s" % (key, show(extra)))
        if v in USABLE and c.get("text_vi") and c.get("text_en") and nums(c["text_vi"]) != nums(c["text_en"]): E("số trong bản Việt và bản Anh khác nhau")
    return ev, src

def report(ev):
    out = ["# Kết quả soát CV", "", "Riêng tư: file này có đường dẫn code, đừng đăng lên mạng.", ""]
    count = {k: sum(c["verdict"] == k for c in ev["claims"]) for k in VERDICT}
    out += ["%d ý: " % len(ev["claims"]) + ", ".join("%s %d" % (VERDICT[k].lower(), n) for k, n in count.items() if n), ""]
    for k in ("conflict", "missing", "needs_you", "partial", "confirmed", "proven"):
        rows = [c for c in ev["claims"] if c["verdict"] == k]
        if not rows: continue
        out += ["## " + VERDICT[k], ""]
        for c in rows:
            out.append("- **%s** (dòng %s): %s" % (c["id"], c.get("cv_line", "?"), c["text"]))
            for e in c.get("evidence", []): out.append("  - %s %s, %s" % (e["repo"], e["commit"][:10], e["path"]))
            for lab, val in (("Code cho thấy", c.get("note")), ("Đã tìm", ", ".join(c.get("searched", [])) if k == "missing" else ""),
                             ("Cần bạn trả lời", c.get("question") if k == "needs_you" else ""), ("Bạn nói", (c.get("user_said") or {}).get("text")),
                             ("Nên viết", c.get("text_vi") or c.get("text_en"))):
                if val: out.append("  - %s: %s" % (lab, val))
            if c.get("ai_assisted"): out.append("  - AI cùng viết phần này: tập giải thích trước khi đi phỏng vấn.")
        out.append("")
    f = BASE / "report.md"; f.write_text("\n".join(out), encoding="utf-8"); print("Đã ghi", f)

def tech(s): return {t.lower().rstrip(".") for t in re.findall(r"(?<![\wÀ-ỹ])[A-Za-z][A-Za-z0-9.+#\-]*(?![\wÀ-ỹ])", s) if re.search(r"[A-Z0-9+#]", t) and len(t) > 1}

def cv(files, jd, clean):
    ev, src = evidence(); claims = {c["id"]: c for c in ev["claims"]}; facts = {f["id"]: f for f in ev.get("facts", [])}
    jdt = tech(Path(jd).read_text(encoding="utf-8")) if jd else set(); used = []
    ban = [h for h in src["hide"]] + [r["id"] for r in src["repos"] if r["kind"] == "employer"]
    for file in files:
        ids_all, per = [], {}
        for n, line in enumerate(Path(file).read_text(encoding="utf-8").splitlines(), 1):
            at = "%s:%d" % (Path(file).name, n); m = TAG.search(line); body = TAG.sub("", line).strip()
            for w in ban:
                if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", body, re.I): errs.append("%s: có từ cần giấu '%s'" % (at, w))
            if sg.hide(body) != body and not (m and all(x.startswith("F") for x in re.findall(r"[CF]\d+", m.group(1)))): errs.append("%s: có chuỗi giống khoá hoặc email ngoài phần liên hệ" % at)
            if not body or body.startswith("#") or re.fullmatch(r"[-*_\s]+", body):
                if nums(body): errs.append("%s: tiêu đề có số nhưng không dẫn nguồn, chuyển số xuống dòng dưới" % at)
                continue
            if not m: errs.append("%s: dòng không dẫn nguồn (thêm <!-- C01 --> hoặc <!-- F1 -->)" % at); continue
            ids = re.findall(r"[CF]\d+", m.group(1)); ids_all += ids; ok = set(); words = ""; levels = []; vs = set()
            for i in ids:
                if i in facts: ok |= nums(facts[i]["text"], True); words += " " + facts[i]["text"]
                elif i in claims:
                    c = claims[i]; vs.add(c["verdict"]); levels.append(c.get("level_proven", "none")); ok |= allowed(c)
                    if c["verdict"] not in USABLE: errs.append("%s: dùng %s đang là '%s'" % (at, i, VERDICT[c["verdict"]]))
                    words += " ".join(["", c.get("text_vi", ""), c.get("text_en", "")])
                else: errs.append("%s: không có mã %s" % (at, i))
            extra = nums(body) - ok
            if extra: errs.append("%s: số không có nguồn: %s" % (at, show(extra)))
            if PROD.search(body) and levels and "production" not in levels: errs.append("%s: nói đã chạy thật nhưng bằng chứng chưa tới mức production" % at)
            new = tech(re.sub(r"^[-*]\s+", "", body)) - tech(words); first = re.sub(r"^[-*]\s+", "", body).split()[0].lower().strip(",:*")
            stuffed = new & jdt
            if stuffed: errs.append("%s: từ khoá lấy từ tin tuyển, không có trong bằng chứng: %s" % (at, ", ".join(sorted(stuffed))))
            if new - jdt - {first}: warns.append("%s: tên riêng không có trong ý được dẫn: %s" % (at, ", ".join(sorted(new - jdt - {first}))))
            if LEAD.search(body) and "partial" in vs: warns.append("%s: động từ 'thiết kế/dẫn dắt' trên ý chỉ đúng một phần" % at)
            if VAGUE.search(body): warns.append("%s: từ phóng đại không có số đo: %s" % (at, VAGUE.search(body).group(0)))
            for i in ids:
                if i.startswith("C"): per.setdefault(i, set()).update(nums(body))
        used.append((Path(file).name, {i for i in ids_all if i.startswith("C")}, per))
    if len(used) == 2:
        a, b = used
        if a[1] ^ b[1]: errs.append("hai bản không dùng cùng ý: %s" % ", ".join(sorted(a[1] ^ b[1])))
        for i in sorted(a[1] & b[1]):
            if a[2][i] != b[2][i]: errs.append("%s: số ở hai bản khác nhau (%s / %s)" % (i, show(a[2][i]) or "không", show(b[2][i]) or "không"))
    if clean and not errs:
        for f in files:
            t = "\n".join(TAG.sub("", x) for x in Path(f).read_text(encoding="utf-8").splitlines()) + "\n"
            o = Path(f).with_suffix(".final.md"); o.write_text(t, encoding="utf-8"); print("Bản sạch:", o)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True); s.add_parser("evidence"); s.add_parser("report")
    q = s.add_parser("cv"); q.add_argument("files", nargs="+"); q.add_argument("--jd"); q.add_argument("--clean", action="store_true")
    a = p.parse_args()
    if a.cmd == "cv": cv(a.files[:2], a.jd, a.clean)
    else:
        ev, _ = evidence()
        if a.cmd == "report" and not errs: report(ev)
    for w in warns: print("CẢNH BÁO", w)
    for e in errs: print("LỖI", e)
    print("LỖI: %d, CẢNH BÁO: %d" % (len(errs), len(warns))); sys.exit(1 if errs else 0)
