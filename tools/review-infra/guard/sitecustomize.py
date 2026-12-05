"""评审禁网护栏：阻断非回环的 socket 连接、DNS 解析与 UDP sendto。

背景：东财域直连探测分钟级即封 IP（push2/push2his/datacenter 共享 IP 级限流），评审沙箱里
任何真实外联都可能连累生产日报。只拦 Python 进程内的 socket；curl/wget 等子进程不在覆盖面，
任务书另行禁止。靠 PYTHONPATH 让解释器启动时自动 import 本文件（sitecustomize 钩子）。

用法（评审席每条 Python 命令都带；或直接用 ../guarded.sh 包装）：
    PYTHONPATH=<仓根>/tools/review-infra/guard REVIEW_NONET_LOG=<沙箱>/nonet.log \\
    PYTHONDONTWRITEBYTECODE=1 <python> <script.py>

解释器约束：本文件会遮蔽解释器自带的 sitecustomize——Homebrew python3 被遮蔽后 pytest 报
No module named 假红（2026-12-05 评审首见）。护栏下全程用 conda Quant-3.11 的 python。

放行：回环地址（127.0.0.0/8、::1、localhost、None、0.0.0.0、空串）与 AF_UNIX——
tests/test_feishu_notify.py 的本机 mock server 走 127.0.0.1。
拦截：其余 connect / connect_ex / getaddrinfo / gethostby* / sendto，抛 OSError(REVIEW_NONET: ...) 并记一行日志。
先判后连：拦截发生在真正发包之前；guard_selftest.py 在护栏未加载时直接退出、不做任何联网尝试。

覆盖面限制（未拦，任务书须另行禁止）：curl/wget 等子进程的外联、sendmsg、原始套接字。
"""
import os
import socket

_LOG = os.environ.get("REVIEW_NONET_LOG", "")
_BLOCK = "REVIEW_NONET"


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
    if text in ("", "localhost", "0.0.0.0", "::1") or text.startswith("127."):
        return
    _note(kind, host)
    raise OSError(f"{_BLOCK}: blocked {kind} to {host!r}（评审护栏禁止外联；东财域探测会封 IP）")


_connect = socket.socket.connect
_connect_ex = socket.socket.connect_ex
_sendto = socket.socket.sendto


def connect(self, address):
    if self.family != socket.AF_UNIX:
        _check("connect", address)
    return _connect(self, address)


def connect_ex(self, address):
    if self.family != socket.AF_UNIX:
        _check("connect_ex", address)
    return _connect_ex(self, address)


def sendto(self, data, *args):
    # sendto(data, address) / sendto(data, flags, address)：地址是最后一个位置参数
    if self.family != socket.AF_UNIX and args and isinstance(args[-1], tuple):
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
