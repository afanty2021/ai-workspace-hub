"""护栏自检：拦截面必须抛 REVIEW_NONET，回环与 AF_UNIX 必须放行。任一不符 exit 1。

末段含「平台无 AF_UNIX」缺席模拟三面（Q-20261209-11：重绑 sitecustomize._AF_UNIX=None，
防 Windows 形态的取反回归在任何平台本地可红）。

护栏未加载时直接 exit 2（GUARD_NOT_LOADED），不做任何联网尝试——否则自检自己就成了外联源。
所以本脚本必须带护栏运行：
    PYTHONPATH=<仓根>/tools/review-infra/guard REVIEW_NONET_LOG=<日志> <python> guard_selftest.py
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
ok &= expect_blocked("connect 1.1.1.1:443", lambda: socket.create_connection(("1.1.1.1", 443), timeout=2))
ok &= expect_blocked("getaddrinfo push2.eastmoney.com",
                     lambda: socket.getaddrinfo("push2.eastmoney.com", 443))
ok &= expect_blocked("gethostbyname open.feishu.cn", lambda: socket.gethostbyname("open.feishu.cn"))
ok &= expect_blocked("gethostbyname_ex open.feishu.cn", lambda: socket.gethostbyname_ex("open.feishu.cn"))
ok &= expect_blocked("connect 93.184.216.34:80（IP 直连，不经 getaddrinfo）",
                     lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("93.184.216.34", 80)))
ok &= expect_blocked("connect_ex 223.5.5.5:53",
                     lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect_ex(("223.5.5.5", 53)))
ok &= expect_blocked("sendto 223.5.5.5:53 (UDP)",
                     lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("223.5.5.5", 53)))
ok &= expect_blocked("gethostbyaddr 8.8.8.8", lambda: socket.gethostbyaddr("8.8.8.8"))
# I-6：主机名借 "127." 前缀过闸的伪装形态——护栏必须按主机名拦，不做前缀放行
ok &= expect_blocked("getaddrinfo 127.evil.com（I-6 前缀伪装形态）",
                     lambda: socket.getaddrinfo("127.evil.com", 443))
# A-I4②：getnameinfo（反向 DNS）同在拦截面
ok &= expect_blocked("getnameinfo (8.8.8.8, 53)", lambda: socket.getnameinfo(("8.8.8.8", 53), 0))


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

# Q-20261209-11 续：模拟「平台无 AF_UNIX」形态（Windows 实况）——把 sitecustomize._AF_UNIX
# 重绑为 None 后，connect/connect_ex/sendto 三面包装必须照常拦截。6fae09a 首版把 AF_UNIX
# 豁免写成闸门条件，Windows 上三面整体短路成永不检查（CI 实测真外联+双 LEAK），且该取反在
# POSIX 上行为等价、其余用例全过——没有这三面模拟，此形态只有 CI 能红。
_af_unix_saved = sitecustomize._AF_UNIX
try:
    sitecustomize._AF_UNIX = None
    ok &= expect_blocked("connect IP 直连（模拟 Windows AF_UNIX 缺席）",
                         lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect(("93.184.216.34", 80)))
    ok &= expect_blocked("connect_ex IP 直连（模拟 Windows AF_UNIX 缺席）",
                         lambda: socket.socket(socket.AF_INET, socket.SOCK_STREAM).connect_ex(("223.5.5.5", 53)))
    ok &= expect_blocked("sendto UDP（模拟 Windows AF_UNIX 缺席）",
                         lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("223.5.5.5", 53)))
finally:
    sitecustomize._AF_UNIX = _af_unix_saved

print("GUARD_SELFTEST", "PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
