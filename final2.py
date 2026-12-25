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
print("=== CURL TEST ===")
stdin, stdout, stderr = client.exec_command('curl -4 -o /dev/null -s -w "%{http_code}" --connect-timeout 5 http://10.0.0.2:8080/')
code = stdout.read().decode().strip()
print(f"http://10.0.0.2:8080/ => {code}")
print("=== TCPDUMP ===")
stdin, stdout, stderr = client.exec_command('timeout 10 tcpdump -i any -n udp port 51820 2>&1')
import time
time.sleep(12)
data = stdout.read().decode()
print(data[:2000])
client.close()
