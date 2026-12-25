import paramiko
import time
host = '89.108.88.107'
user = 'root'
password = '1kgNJu7zHsk9F2Kj'
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, username=user, password=password, timeout=10)
print("=== WG SHOW ===")
stdin, stdout, stderr = client.exec_command('wg show')
print(stdout.read().decode()[:500])
print("=== IFACE ===")
stdin, stdout, stderr = client.exec_command('ip addr show wg0')
print(stdout.read().decode()[:300])
print("=== Wait 10s and re-check ===")
client.close()
