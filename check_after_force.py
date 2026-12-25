import paramiko
host = '89.108.88.107'
user = 'root'
password = '1kgNJu7zHsk9F2Kj'
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, username=user, password=password, timeout=10)
print("=== WG SHOW ===")
stdin, stdout, stderr = client.exec_command('wg show')
print(stdout.read().decode()[:500])
print("=== WG0 STATS ===")
stdin, stdout, stderr = client.exec_command('ip -s link show wg0')
print(stdout.read().decode()[:300])
print("=== TCPDUMP 5s ===")
stdin, stdout, stderr = client.exec_command('timeout 8 tcpdump -i any -n host 213.222.235.22 2>&1')
import time
time.sleep(10)
data = stdout.read().decode()
print(data[:2000])
client.close()
