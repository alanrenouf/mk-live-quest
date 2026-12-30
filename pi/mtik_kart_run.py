import subprocess, sys
sys.path.insert(0, "/home/hatch/workspace/home-lab-vcf/.sol")
from credlib import get
user, pw = get("MikroTik CRS304")
payload = user + "\n" + pw + "\n"
cmd = "~/bmc-venv/bin/python ~/mtik_kart.py " + " ".join(sys.argv[1:])
res = subprocess.run(["/home/hatch/workspace/home-lab-vcf/alienware-ssh.sh", cmd],
                     input=payload, capture_output=True, text=True, timeout=180)
print(res.stdout)
if res.stderr.strip():
    print("STDERR:", res.stderr.strip()[-500:])
