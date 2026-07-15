# Enterprise-Grade Async SSH Active Defense System (Sentinel Engine)

> Designed and engineered to demonstrate technical capabilities in security automation, production-level Python scripting, and infrastructure orchestration for the Bizycorp Technical Team.

## 🏗️ How Sentinel Works
Sentinel Engine is an engineered solution built from scratch using asynchronous programming to protect Linux infrastructure in real-time.

* **Non-Blocking Log Tailing:** Utilizes Python’s `asyncio` to trail `/var/log/auth.log` in real-time, ensuring zero polling and immediate detection.
* **Stateful Persistence:** Maintains an SQLite3 database to track failed attempts per IP, managing automated TTL (Time-To-Live) for bans dynamically.
* **Automated Firewall Orchestration:** Orchestrates the Linux `iptables` firewall to drop traffic from the attacker's IP instantly upon hitting 5 failed attempts.
* **Async Incident Response (Email):** Offloads the SMTP email alert task to a non-blocking thread pool (`asyncio.to_thread`), ensuring log monitoring latency is never compromised.

## 🚀 Execution Logs & Proof of Concept (PoC)

Tested successfully using **Hydra** on a local Kali Linux environment:

### 1. Sentinel Engine Active Monitoring & Block Execution
```bash
[+] Sentinel Engine සක්රීයයි. /var/log/auth.log මනිටර් කරමින් පවතී...
[-] Failed attempt from 127.0.0.1 (1/5)
[-] Failed attempt from 127.0.0.1 (2/5)
[-] Failed attempt from 127.0.0.1 (3/5)
[-] Failed attempt from 127.0.0.1 (4/5)
[!] Brute-force detected from 127.0.0.1! Activating firewall ban...
[+] SUCCESS: 127.0.0.1 බ්ලක් කරන ලදී. Unban වන්න: 2026-07-14T22:50:52.596997
[+] Email Alert එක සර්ථකව Nirmaljanidu0@gmail.com වත යවන ලදී.
