import paramiko
host = '89.108.88.107'
user = 'root'
password = '1kgNJu7zHsk9F2Kj'
client = paramiko.SSHClient()
client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
client.connect(host, username=user, password=password, timeout=10)
print("=== SAVED CONFIG ===")
stdin, stdout, stderr = client.exec_command('cat /etc/wireguard/wg0.conf')
print(stdout.read().decode()[:500])
print("=== EOF ===")
client.close()
