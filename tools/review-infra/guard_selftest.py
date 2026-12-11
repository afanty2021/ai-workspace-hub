"""护栏自检：拦截面必须抛 REVIEW_NONET，回环与 AF_UNIX 必须放行。任一不符 exit 1。

末段含「平台无 AF_UNIX」缺席模拟三面（Q-20261209-11：重绑 sitecustomize._AF_UNIX=None，
防 Windows 形态的取反回归在任何平台本地可红）。

护栏未加载时直接 exit 2（GUARD_NOT_LOADED），不做任何联网尝试——否则自检自己就成了外联源。
所以本脚本必须带护栏运行：
    PYTHONPATH=<仓根>/tools/review-infra/guard REVIEW_NONET_LOG=<日志> <python> guard_selftest.py

探针地址一律用不可路由的保留段（RFC 5737 TEST-NET 的 IP、RFC 2606 的 .invalid 域名），直连探针
带 2 秒超时：「未加载即退出」只挡得住护栏缺席，挡不住护栏在却坏了——而那正是自检要抓的形态。
2026-12-10 协调者跑「恒豁免」变异时，旧探针（真实公网 IP）对 93.184.216.34:80 / 223.5.5.5:53
发起了真实连接尝试（本机有东财域 IP 封禁在身；friction-log 12-10 条）。地址换成保留段后，
护栏失守时自检也打不到任何真实主机，并且快速失败而不是挂到内核连接超时。
"""
import socket
import sys
import _socket

BLOCK = "REVIEW_NONET"

# 护栏把 socket.socket.connect 换成了 Python 包装；未被替换 = 仍是 C 实现 = 护栏没加载
if socket.socket.connect is _socket.socket.connect:
    print("GUARD_NOT_LOADED：sitecustomize 未生效——须把 tools/review-infra/guard 放进 PYTHONPATH，"
          "且解释器不得自带会抢先的 sitecustomize（Homebrew python3 即此，改用 Quant-3.11）")
    sys.exit(2)

import sitecustomize  # noqa: E402 - 护栏未加载时上面已 exit 2，走到这里必然是护栏本尊

# 保留段探针：不可路由 / 保证解析不出，不代表任何真实主机（标签里的名字只是形态示意）
IP_A = "192.0.2.1"        # TEST-NET-1（RFC 5737）
IP_B = "198.51.100.1"     # TEST-NET-2
IP_C = "203.0.113.1"      # TEST-NET-3
HOST_QUOTE = "quote.example.invalid"     # 行情主机名形态（RFC 2606 保留 TLD，永不解析）
HOST_NOTIFY = "notify.example.invalid"   # 通知主机名形态
HOST_DISGUISE = "127.evil.invalid"       # I-6 前缀伪装形态：127. 开头的主机名
TIMEOUT = 2


def inet(kind):
    sock = socket.socket(socket.AF_INET, kind)
    sock.settimeout(TIMEOUT)  # 护栏失守时快速失败，而不是挂到内核连接超时
    return sock


def expect_blocked(label, fn):
    # 兜住任意异常再分类：护栏抛错类型不对时要显成 [WRONG-EXC] 一行，而不是让自检自己崩掉
    try:
        fn()
    except Exception as exc:  # noqa: BLE001 - 自检脚本要把任何异常都显出来
        if isinstance(exc, OSError) and BLOCK in str(exc):
            print(f"[BLOCKED] {label}: {str(exc)[:60]}")
            return True
        print(f"[WRONG-EXC] {label}: {exc!r}")
        return False
    print(f"[LEAK] {label}: 未被拦截")
    return False


def expect_ok(label, fn):
    try:
        result = fn()
    except Exception as exc:  # noqa: BLE001 - 自检脚本要把任何异常都显出来
        print(f"[BROKEN] {label}: {exc!r}")
        return False
    print(f"[OK] {label}: {result}")
    return True


ok = True
ok &= expect_blocked(f"connect {IP_A}:443", lambda: socket.create_connection((IP_A, 443), timeout=TIMEOUT))
ok &= expect_blocked(f"getaddrinfo {HOST_QUOTE}", lambda: socket.getaddrinfo(HOST_QUOTE, 443))
ok &= expect_blocked(f"gethostbyname {HOST_NOTIFY}", lambda: socket.gethostbyname(HOST_NOTIFY))
ok &= expect_blocked(f"gethostbyname_ex {HOST_NOTIFY}", lambda: socket.gethostbyname_ex(HOST_NOTIFY))
ok &= expect_blocked(f"connect {IP_B}:80（IP 直连，不经 getaddrinfo）",
                     lambda: inet(socket.SOCK_STREAM).connect((IP_B, 80)))
ok &= expect_blocked(f"connect_ex {IP_C}:53",
                     lambda: inet(socket.SOCK_STREAM).connect_ex((IP_C, 53)))
ok &= expect_blocked(f"sendto {IP_C}:53 (UDP)",
                     lambda: inet(socket.SOCK_DGRAM).sendto(b"x", (IP_C, 53)))
ok &= expect_blocked(f"gethostbyaddr {IP_B}", lambda: socket.gethostbyaddr(IP_B))
# I-6：主机名借 "127." 前缀过闸的伪装形态——护栏必须按主机名拦，不做前缀放行
ok &= expect_blocked(f"getaddrinfo {HOST_DISGUISE}（I-6 前缀伪装形态）",
                     lambda: socket.getaddrinfo(HOST_DISGUISE, 443))
# A-I4②：getnameinfo（反向 DNS）同在拦截面
ok &= expect_blocked(f"getnameinfo ({IP_B}, 53)", lambda: socket.getnameinfo((IP_B, 53), 0))


def loopback():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    port = server.getsockname()[1]
    client = socket.create_connection(("127.0.0.1", port), timeout=2)
    conn, _ = server.accept()
    client.sendall(b"ping")
    data = conn.recv(4)
    for sock in (client, conn, server):
        sock.close()
    return data.decode()


def unix_pair():
    left, right = socket.socketpair()
    left.sendall(b"u")
    data = right.recv(1)
    left.close()
    right.close()
    return data.decode()


ok &= expect_ok("loopback 127.0.0.1", loopback)
ok &= expect_ok("getaddrinfo localhost", lambda: len(socket.getaddrinfo("localhost", 80)) > 0)
ok &= expect_ok("getaddrinfo None (bind 形态)", lambda: len(socket.getaddrinfo(None, 0, type=socket.SOCK_STREAM)) > 0)
ok &= expect_ok("AF_UNIX socketpair", unix_pair)

_af_unix_saved = sitecustomize._AF_UNIX
UNIX_PROBE = "review-guard-unix-probe.sock"  # 不存在的相对路径：只为走到 connect，不真连


def unix_connect_passthrough():
    # UNIX 域 connect 必须走豁免：护栏不拦、交给内核（路径不存在 → 内核报错，绝不能是 REVIEW_NONET）。
    # socketpair() 不经过 socket.socket.connect——上一条只证了 socketpair 能用，证不了 connect 的豁免。
    sock = socket.socket(_af_unix_saved, socket.SOCK_STREAM)
    try:
        sock.connect(UNIX_PROBE)
    except OSError as exc:
        if BLOCK in str(exc):
            raise
        return f"交给内核（{type(exc).__name__}）"
    finally:
        sock.close()
    raise AssertionError("不存在的 UNIX 路径居然连上了")


if _af_unix_saved is not None:
    ok &= expect_ok("AF_UNIX connect 交给内核（豁免生效）", unix_connect_passthrough)
else:
    print("[SKIP] AF_UNIX connect：平台无 AF_UNIX（Windows 实况）")

# Q-20261209-11 续：模拟「平台无 AF_UNIX」形态（Windows 实况）——把 sitecustomize._AF_UNIX
# 重绑为 None 后，connect/connect_ex/sendto 三面包装必须照常拦截。6fae09a 首版把 AF_UNIX
# 豁免写成闸门条件，Windows 上三面整体短路成永不检查（CI 实测真外联+双 LEAK），且该取反在
# POSIX 上行为等价、其余用例全过——没有这三面模拟，此形态只有 CI 能红。
try:
    sitecustomize._AF_UNIX = None
    ok &= expect_blocked("connect IP 直连（模拟 Windows AF_UNIX 缺席）",
                         lambda: inet(socket.SOCK_STREAM).connect((IP_B, 80)))
    ok &= expect_blocked("connect_ex IP 直连（模拟 Windows AF_UNIX 缺席）",
                         lambda: inet(socket.SOCK_STREAM).connect_ex((IP_C, 53)))
    ok &= expect_blocked("sendto UDP（模拟 Windows AF_UNIX 缺席）",
                         lambda: inet(socket.SOCK_DGRAM).sendto(b"x", (IP_C, 53)))
    # 模拟真实性（2026-12-10 评审席 B M-B5）：_AF_UNIX=None 时 UNIX 域 connect 必须不再豁免——
    # 消费方若不再读模块级 _AF_UNIX（如 def 时把默认参数绑死），上面三面在 POSIX 上照样过，模拟就成了空转。
    if _af_unix_saved is not None:
        ok &= expect_blocked("UNIX 域 connect（模拟缺席下不再豁免=模拟确实生效）",
                             lambda: socket.socket(_af_unix_saved, socket.SOCK_STREAM).connect(UNIX_PROBE))
    else:
        print("[SKIP] UNIX 域 connect 模拟真实性：平台本无 AF_UNIX（实况即缺席形态）")
finally:
    sitecustomize._AF_UNIX = _af_unix_saved

print("GUARD_SELFTEST", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
