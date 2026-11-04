"""host.py 单测：三种 Host 结构、get_host not_implemented。"""
from aiflow.core.host import Host, LocalHost, SshHost, WinHost, get_host


def test_localhost_is_host():
    assert isinstance(LocalHost(), Host)


def test_sshhost_fields():
    h = SshHost(host="192.168.1.50", user="root")
    assert h.port == 22
    assert h.name == "ssh"


def test_winhost_is_host():
    assert isinstance(WinHost(), Host)


def test_all_hosts_return_not_implemented():
    for h in (LocalHost(), SshHost(host="x", user="y"), WinHost()):
        for fn in (h.run, h.put, h.get):
            try:
                r = fn(["echo", "hi"]) if fn == h.run else fn("s", "d")
            except TypeError:
                r = fn()
            assert r.status.value == "not_implemented"


def test_get_host_not_implemented():
    r = get_host({"type": "local"})
    assert r.status.value == "not_implemented"
