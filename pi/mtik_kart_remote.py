import sys, paramiko
mode = sys.argv[1]
arg = sys.argv[2] if len(sys.argv) > 2 else ""
lines = sys.stdin.read().splitlines()
user, pw = lines[0], lines[1]
c = paramiko.SSHClient()
c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
c.connect("<mikrotik-address>", username=user, password=pw, timeout=15, allow_agent=False, look_for_keys=False)
def run(cmd):
    _, out, err = c.exec_command(cmd, timeout=30)
    return out.read().decode() + err.read().decode()

AW_MAC = "<base-station-mac>"  # Alienware ethernet (enp111s0)

if mode == "inspect":
    print("== interface status ==")
    print(run('/interface print brief where name~"ether"'))
    print("== ethernet detail (link/speed) ==")
    print(run('/interface ethernet print brief'))
    print("== bridge ports ==")
    print(run('/interface bridge port print detail'))
    print("== bridge hosts: Alienware ethernet MAC ==")
    print(run(f'/interface bridge host print where mac-address={AW_MAC}'))
    print("== all bridge hosts on ether1/ether4 ==")
    print(run('/interface bridge host print where on-interface~"ether1" or on-interface~"ether4"'))
    print("== recent log ==")
    print(run('/log print last=40'))
elif mode == "setlan":
    port = arg
    assert port in ("ether1", "ether4"), port
    print(run(f'/interface bridge port set [find interface={port}] pvid=1 comment="alienware-bench-lan"'))
    # Ensure VLAN 1 (home LAN) has this port untagged and not tagged elsewhere.
    print(run(f'/interface bridge vlan print detail where vlan-ids=1'))
    print("== bridge port after ==")
    print(run(f'/interface bridge port print detail where interface={port}'))
    print("== bridge hosts: Alienware MAC after ==")
    print(run(f'/interface bridge host print where mac-address={AW_MAC}'))
c.close()
