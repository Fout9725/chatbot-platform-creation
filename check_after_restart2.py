import paramiko
host = '89.108.88.107'
user = 'root'
password = '1kgNJu7zHsk9F2Kj'
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, username=user, password=password, timeout=10)
print("=== WG SHOW (after 10s) ===")
stdin, stdout, stderr = client.exec_command('wg show')
print(stdout.read().decode()[:500])
print("=== CURL TEST ===")
stdin, stdout, stderr = client.exec_command('curl -4 -o /dev/null -s -w "%{http_code}" --connect-timeout 5 http://10.0.0.2:8080/')
code = stdout.read().decode().strip()
print(f"http://10.0.0.2:8080/ => {code}")
print("=== TCPDUMP on 51820 ===")
stdin, stdout, stderr = client.exec_command('timeout 5 tcpdump -i any -n udp port 51820 2>&1')
time.sleep(7)
data = stdout.read().decode()
print(data[:1000])
client.close()
