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
print("=== TCPDUMP 10s ===")
stdin, stdout, stderr = client.exec_command('timeout 10 tcpdump -i any -n udp port 51820 -v 2>&1')
import time
time.sleep(12)
data = stdout.read().decode()
print(data[:2000])
client.close()
