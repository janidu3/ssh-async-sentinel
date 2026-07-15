import asyncio
import re
import sqlite3
import sys
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta

# --- ✉️ GMAIL CONFIGURATION ---
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
SENDER_EMAIL = "nirmaljanidu0@gmail.com"       # 💡 උඹේ Gmail ලිපිනය මෙතනට දාන්න
SENDER_PASSWORD = "kyna oepd dbkd rvfp"    # 💡 අර ගත්ත අකුරු 16 App Password එක මෙතනට දාන්න
RECEIVER_EMAIL = "Nirmaljanidu0@gmail.com"     # 💡 ඇලර්ට් එක එන්න ඕන ඊමේල් එක (උඹේම එක වුණත් කමක් නැහැ)

# --- SYSTEM CONFIGURATION ---
LOG_FILE = "/var/log/auth.log"
BAN_THRESHOLD = 5
BAN_DURATION_MINUTES = 10  
CHECK_INTERVAL = 0.5       

class SentinelMailDefense:
    def __init__(self):
        self.db_path = "sentinel_defense.db"
        self.failed_regex = re.compile(r"Failed password for .* from (\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})")
        self.init_db()

    def init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS bans (
                    ip TEXT PRIMARY KEY,
                    fail_count INTEGER DEFAULT 0,
                    banned_until TEXT,
                    is_active INTEGER DEFAULT 0
                )
            """)
            conn.commit()

    def _send_email_blocking(self, ip, duration):
        """පසුබිමෙන් (Background thread) ඊමේල් එක යැවීමේ සැබෑ ක්‍රියාවලිය"""
        if SENDER_EMAIL == "your_email@gmail.com":
            return # CONFIGURATION කරලා නැත්නම් ස්කිප් කරයි
            
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = RECEIVER_EMAIL
        msg['Subject'] = f"🚨 SECURITY ALERT: SSH Brute-Force Blocked ({ip})"

        body = f"""
        ==================================================
        🚨 CRITICAL SECURITY ALERT - SENTINEL ENGINE 🚨
        ==================================================
        
        Incident Details:
        -----------------
        Event:         SSH Brute-Force Attack Detected!
        Attacker IP:   {ip}
        Action Taken:  Blocked via iptables Firewall.
        Ban Duration:  {duration} Minutes (Temporary TTL).
        Timestamp:     {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

        --------------------------------------------------
        Status: Active Defense Triggered Successfully.
        ==================================================
        """
        msg.attach(MIMEText(body, 'plain'))

        try:
            # Gmail SMTP සර්වර් එකට සම්බන්ධ වීම
            server = smtplib.SMTP(SMTP_SERVER, SMTP_PORT)
            server.starttls() # සෙකියුර් කනෙක්ෂන් එකක් ගැනීම
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, msg.as_string())
            server.quit()
            print(f"[+] Email Alert එක සාර්ථකව {RECEIVER_EMAIL} වෙත යවන ලදී.")
        except Exception as e:
            print(f"[x] Email Error: {e}")

    async def send_email_alert(self, ip, duration):
        """Blocking SMTP එක Async එක ඇතුලේ ලැග් නොවී දුවන්න Thread එකකට දැමීම"""
        await asyncio.to_thread(self._send_email_blocking, ip, duration)

    async def run_command(self, cmd):
        proc = await asyncio.create_subprocess_shell(
            cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        await proc.communicate()
        return proc.returncode == 0

    async def monitor_logs(self):
        print(f"[+] Sentinel Engine සක්‍රීයයි. {LOG_FILE} මොනිටර් කරමින් පවතී...")
        
        if not os.path.exists(LOG_FILE):
            print(f"[x] Error: {LOG_FILE} හමු නොවීය!")
            return

        with open(LOG_FILE, "r") as f:
            f.seek(0, 2)  
            while True:
                line = f.readline()
                if not line:
                    await asyncio.sleep(CHECK_INTERVAL)
                    continue

                match = self.failed_regex.search(line)
                if match:
                    ip = match.group(1)
                    await self.handle_failed_attempt(ip)

    async def handle_failed_attempt(self, ip):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT fail_count, is_active FROM bans WHERE ip = ?", (ip,))
            row = cursor.fetchone()

            if row and row[1] == 1:
                return  

            fail_count = (row[0] + 1) if row else 1

            if fail_count >= BAN_THRESHOLD:
                unban_time = (datetime.now() + timedelta(minutes=BAN_DURATION_MINUTES)).isoformat()
                print(f"[!] Brute-force detected from {ip}! Activating firewall ban...")
                
                success = await self.run_command(f"sudo iptables -A INPUT -s {ip} -j DROP")
                if success:
                    cursor.execute(
                        "INSERT OR REPLACE INTO bans (ip, fail_count, banned_until, is_active) VALUES (?, ?, ?, 1)",
                        (ip, fail_count, unban_time)
                    )
                    print(f"[+] SUCCESS: {ip} බ්ලොක් කරන ලදී. Unban වෙන්නේ: {unban_time}")
                    
                    # 📩 Async විදිහට Email එක Trigger කිරීම
                    asyncio.create_task(self.send_email_alert(ip, BAN_DURATION_MINUTES))
            else:
                cursor.execute(
                    "INSERT OR REPLACE INTO bans (ip, fail_count, banned_until, is_active) VALUES (?, ?, NULL, 0)",
                    (ip, fail_count)
                )
                print(f"[-] Failed attempt from {ip} ({fail_count}/{BAN_THRESHOLD})")
            
            conn.commit()

    async def unban_scheduler(self):
        while True:
            await asyncio.sleep(10)  
            now = datetime.now().isoformat()
            
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT ip FROM bans WHERE is_active = 1 AND banned_until <= ?", (now,))
                expired_bans = cursor.fetchall()

                for (ip,) in expired_bans:
                    print(f"[~] Ban expired for {ip}. Removing firewall restriction...")
                    success = await self.run_command(f"sudo iptables -D INPUT -s {ip} -j DROP")
                    if success:
                        cursor.execute("UPDATE bans SET fail_count = 0, banned_until = NULL, is_active = 0 WHERE ip = ?", (ip,))
                        print(f"[+] SUCCESS: {ip} සාර්ථකව අන්බෑන් කරන ලදී.")
                
                conn.commit()

    async def main(self):
        await asyncio.gather(
            self.monitor_logs(),
            self.unban_scheduler()
        )

if __name__ == "__main__":
    if os.geteuid() != 0:
        print("[x] Error: කරුණාකර මෙම ස්ක්‍රිප්ට් එක root (sudo python3 ...) ලෙස ක්‍රියාත්මක කරන්න.")
        sys.exit(1)
        
    sentinel = SentinelMailDefense()
    try:
        asyncio.run(sentinel.main())
    except KeyboardInterrupt:
        print("\n[+] Sentinel Engine නවත්වන ලදී.")
