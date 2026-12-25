import paramiko
import time
host = '89.108.88.107'
user = 'root'
password = '1kgNJu7zHsk9F2Kj'
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, username=user, password=password, timeout=10)

print("=== WG SHOW DETAIL ===")
stdin, stdout, stderr = client.exec_command('wg show wg0')
print(stdout.read().decode()[:500])

print("=== WG0 STATS ===")
stdin, stdout, stderr = client.exec_command('ip -s -d link show wg0')
print(stdout.read().decode()[:500])

print("=== LATEST KERNEL MSG ===")
stdin, stdout, stderr = client.exec_command('dmesg | tail -10')
print(stdout.read().decode()[:1000])

print("=== TCPDUMP BIDIRECT on 51820 with 15s ===")
stdin, stdout, stderr = client.exec_command('timeout 15 tcpdump -i any -n udp port 51820 -v 2>&1')
time.sleep(17)
data = stdout.read().decode()
print(data[:2000])
client.close()
