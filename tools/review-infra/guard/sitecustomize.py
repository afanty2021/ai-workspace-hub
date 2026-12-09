"""评审禁网护栏：阻断非回环的 socket 连接、DNS 解析与 UDP sendto。

背景：东财域直连探测分钟级即封 IP（push2/push2his/datacenter 端点级限流为主，快照/基金
端点不同池——2026-12-07 评审 D5-c 勘正措辞），评审沙箱里任何真实外联都可能连累生产日报。
只拦 Python 进程内的 socket；curl/wget 等子进程不在覆盖面，任务书另行禁止。靠 PYTHONPATH
让解释器启动时自动 import 本文件（sitecustomize 钩子）。

用法（评审席每条 Python 命令都带；或直接用 ../guarded.sh 包装）：
    PYTHONPATH=<仓根>/tools/review-infra/guard REVIEW_NONET_LOG=<沙箱>/nonet.log \\
    PYTHONDONTWRITEBYTECODE=1 <python> <script.py>

解释器约束：本文件会遮蔽解释器自带的 sitecustomize——Homebrew python3 被遮蔽后 pytest 报
No module named 假红（2026-12-05 评审首见）。护栏下全程用 conda Quant-3.11 的 python。

放行：回环/未指定地址（127.0.0.0/8、::1、::、0.0.0.0、None、空串）、字面 "localhost"
与 AF_UNIX（Windows 无 AF_UNIX，getattr 容缺、AF_UNIX 腿自然不存在）——tests/test_feishu_notify.py
的本机 mock server 走 127.0.0.1。
拦截：其余一切。2026-12-07 评审 I-6 修根：先按 ip_address 解析再判回环，主机名一律拦——
原实现 `text.startswith("127.")` 会放行 "127.evil.com" 这类伪装主机名（解析后指向任意 IP）。
拦截面：connect / connect_ex / sendto / getaddrinfo / gethostbyname(+_ex) / gethostbyaddr /
getnameinfo（反向解析也走 DNS），抛 OSError(REVIEW_NONET: ...) 并记一行日志。
先判后连：拦截发生在真正发包之前；guard_selftest.py 在护栏未加载时直接退出、不做任何联网尝试。

覆盖面限制（未拦，任务书须另行禁止；2026-12-07 评审 A-I4①② 补记）：curl/wget 等子进程的
外联、`import _socket` 直用 C 层类型（_socket.socket.connect 仍是原始实现，本包装只换
socket.socket 层）、sendmsg、原始套接字。
"""
import ipaddress
import os
import socket

_LOG = os.environ.get("REVIEW_NONET_LOG", "")
_BLOCK = "REVIEW_NONET"
# Windows 的 socket 模块没有 AF_UNIX——用 getattr 容缺（硬引会在包装函数里抛 AttributeError）。
_AF_UNIX = getattr(socket, "AF_UNIX", None)


def _exempt_unix(sock):
    """AF_UNIX 豁免只作豁免不作闸门：平台有 AF_UNIX 且本 socket 是 UNIX 域才豁免，其余一律过闸。

    Q-20261209-11 教训：6fae09a 首版把豁免写成闸门条件（_AF_UNIX is not None and
    family != _AF_UNIX），Windows 上 _AF_UNIX=None 使条件恒假、connect/connect_ex/sendto
    三面整体短路成永不检查——CI 实测 connect 真外联 TimeoutError(10060)+connect_ex/sendto
    双 [LEAK]。该取反在 POSIX 上行为等价、本地测试证不出，guard_selftest 的「缺席模拟」
    三面让它在任何平台都能红。
    """
    return _AF_UNIX is not None and sock.family == _AF_UNIX


def _note(kind, host):
    if not _LOG:
        return
    try:
        with open(_LOG, "a", encoding="utf-8") as handle:
            handle.write(f"{kind}\t{host!r}\n")
    except OSError:
        pass


def _host(address):
    try:
        if isinstance(address, (tuple, list)) and address:
            return address[0]
        return address
    except Exception:
        return str(address)


def _check(kind, address):
    host = _host(address)
    if host is None:
        return
    text = str(host)
    if text in ("", "localhost"):
        return
    try:  # I-6：先按 IP 字面量解析再判回环——主机名借 "127." 前缀过闸的形态堵死
        ip = ipaddress.ip_address(text)
    except ValueError:
        _note(kind, host)
        raise OSError(f"{_BLOCK}: blocked {kind} to {host!r}（评审护栏禁止外联；东财域探测会封 IP）") from None
    if ip.is_loopback or ip.is_unspecified:  # 127.0.0.0/8、::1、::、0.0.0.0
        return
    _note(kind, host)
    raise OSError(f"{_BLOCK}: blocked {kind} to {host!r}（评审护栏禁止外联；东财域探测会封 IP）")


_connect = socket.socket.connect
_connect_ex = socket.socket.connect_ex
_sendto = socket.socket.sendto


def connect(self, address):
    if not _exempt_unix(self):
        _check("connect", address)
    return _connect(self, address)


def connect_ex(self, address):
    if not _exempt_unix(self):
        _check("connect_ex", address)
    return _connect_ex(self, address)


def sendto(self, data, *args):
    # sendto(data, address) / sendto(data, flags, address)：地址是最后一个位置参数
    if not _exempt_unix(self) and args and isinstance(args[-1], tuple):
        _check("sendto", args[-1])
    return _sendto(self, data, *args)


socket.socket.connect = connect
socket.socket.connect_ex = connect_ex
socket.socket.sendto = sendto

_getaddrinfo = socket.getaddrinfo


def getaddrinfo(host, port, *args, **kwargs):
    _check("getaddrinfo", host)
    return _getaddrinfo(host, port, *args, **kwargs)


socket.getaddrinfo = getaddrinfo


def _wrap_resolver(name, original):
    def resolver(host, *args, **kwargs):
        _check(name, host)
        return original(host, *args, **kwargs)

    return resolver


for _name in ("gethostbyname", "gethostbyname_ex", "gethostbyaddr"):
    setattr(socket, _name, _wrap_resolver(_name, getattr(socket, _name)))

_getnameinfo = socket.getnameinfo  # A-I4②：反向解析同样走 DNS，纳入拦截面


def getnameinfo(sockaddr, flags):
    _check("getnameinfo", sockaddr)
    return _getnameinfo(sockaddr, flags)


socket.getnameinfo = getnameinfo
