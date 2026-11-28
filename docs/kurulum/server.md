# KOÇ AI server setup (for the admin, step by step)

Turkish version: [sunucu.md](sunucu.md). For day-to-day maintenance after setup: [bakim.md](bakim.md) (Turkish only).

Goal: publish the app on a free server (Oracle Cloud Always Free) so anyone with an account can open it in a
browser. The heavy work (data scanning, models) stays on your home computer; each week the home computer sends a
"package" to the server. The server only serves the app, keeps coach accounts, and takes a nightly backup.

Replace anything written as `<...>` with your own value. Do NOT write real passwords, keys or addresses into this
repository: they live only in the home `backend/.env`, the home `~/.ssh` folder, and the server's `/srv/kocai/.env`.

Each step says where the command runs: **[HOME]** = your Windows computer (PowerShell), **[SERVER]** = the Oracle
server (after connecting over SSH).

## 1. Oracle Cloud account

1. Sign up at https://www.oracle.com/cloud/free/.
2. Signup asks for **card verification** (a small temporary hold; nothing is charged if you stay within the free tier).
3. **Choose the home region carefully: it cannot be changed later.** Pick one close to you (e.g. Frankfurt). Free ARM
   capacity in a region can be full; if you get an "out of capacity" error when creating the machine, try again later.
4. Oracle's terms change over time (ARM quota, reclaiming of idle machines, etc.). Check the current Always Free
   terms before you start. The numbers in this document come from research done on 26 November 2026.

## 2. SSH key (at home)

You connect to the server with a key, not a password; the weekly delivery from your home computer uses the same key.

**[HOME]** (PowerShell):

```powershell
ssh-keygen -t ed25519 -f $HOME\.ssh\kocai_ed25519
```

If it asks for a passphrase, leave it empty (the automatic delivery cannot type a passphrase). Two files are created:
`kocai_ed25519` (private, never share) and `kocai_ed25519.pub` (public, given to the server).
To view the public key: `Get-Content $HOME\.ssh\kocai_ed25519.pub`

## 3. Create the ARM server

In the Oracle console, **Compute > Instances > Create instance**:

- Image: **Canonical Ubuntu 24.04** (aarch64 / ARM build).
- Shape: **VM.Standard.A1.Flex**, **2 OCPU, 12 GB memory** (the Always Free limit as of 18 August 2026).
- Network: assign a public IPv4, then make it a **Reserved public IP** so the address never changes.
- SSH key: paste the contents of `kocai_ed25519.pub` under "paste public key".
- Disk: the default may be enough; packages and models take space, so keep it as large as the free limit allows.

When it is created, note the public IP; this document calls it `<server-ip>`. The Ubuntu image's user name is
`ubuntu`. Test the connection:

**[HOME]**
```powershell
ssh -i $HOME\.ssh\kocai_ed25519 ubuntu@<server-ip>
```

## 4. Firewall (two layers)

Only 22 (SSH), 80 and 443 (web) should be open. They are set in two places:

1. **Oracle security list:** in the console, the server's subnet (VCN > Subnet > Security List) > **Add Ingress Rules**.
   Source `0.0.0.0/0`, TCP, destination ports `80` and `443` (two rules; 22 is already open).
   You may add a UDP rule for 443 as well (HTTP/3; optional).
2. **`ufw` on the server:** Ubuntu's own firewall. **[SERVER]**
   ```bash
   sudo ufw allow 22/tcp
   sudo ufw allow 80/tcp
   sudo ufw allow 443/tcp
   sudo ufw allow 443/udp
   sudo ufw enable
   ```
   Do not run `enable` before allowing 22, or you will lock yourself out.

3. **SSH with keys only:** Oracle's Ubuntu image ships with SSH password login disabled; verify it.
   **[SERVER]**
   ```bash
   sudo sshd -T | grep passwordauthentication
   ```
   The output must be `passwordauthentication no`. If it says `yes`, set `PasswordAuthentication no` in
   `/etc/ssh/sshd_config` (and the files under `/etc/ssh/sshd_config.d/`) and run `sudo systemctl restart ssh`;
   first make sure you can connect with the key.

Note: Oracle's Ubuntu image can also ship `iptables` rules. If the site is unreachable from outside, check with
`sudo iptables -L INPUT -n --line-numbers` whether 80/443 are blocked.

Why two layers: the Oracle list guards network entry, ufw guards the machine itself. The database and application
ports are never exposed anyway (in `compose.sunucu.yml` only the web service publishes 80/443).

## 5. Install Docker

**[SERVER]**
```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
```
Then disconnect and reconnect (group membership applies to new sessions) and test: `docker compose version`.
The weekly delivery runs `docker` on the server, so this group membership is required.

## 6. Domain name (DuckDNS, free)

HTTPS certificates need a domain name.

1. Sign in at https://www.duckdns.org.
2. Type the subdomain you want (`<subdomain>`), add it, and enter `<server-ip>` as the IP.
3. The full name is `<subdomain>.duckdns.org`. Because the IP is fixed, this is set **once**; no continuous updating
   is needed. If the server IP ever changes, enter it again on the DuckDNS page.

## 7. Server folder and the first copy of the code

Everything on the server lives under `/srv/kocai`. On first setup you send the code from home by hand once
(afterwards, code arrives and is installed automatically with the weekly package).

**[SERVER]**
```bash
sudo mkdir -p /srv/kocai
sudo chown ubuntu:ubuntu /srv/kocai
id -u        # note the number (usually 1000 or 1001): it is KOC_UID in .env
```

**[HOME]** (in the repository folder; the archive is taken from the latest commit, so commit your changes first):
```powershell
git -c core.autocrlf=false archive --format=tar.gz -o $env:TEMP\kod.tar.gz HEAD
scp -i $HOME\.ssh\kocai_ed25519 $env:TEMP\kod.tar.gz ubuntu@<server-ip>:/srv/kocai/
```
(`core.autocrlf=false`: on Windows, files must not enter the archive with CRLF line endings; the server is Linux.)

**[SERVER]**
```bash
cd /srv/kocai
mkdir -p kod && tar -xzf kod.tar.gz -C kod && rm kod.tar.gz
cp -r kod/deploy ./deploy
cp kod/compose.sunucu.yml ./compose.sunucu.yml
chmod 755 deploy/*.sh
cp deploy/.env.ornek .env
chmod 600 .env
nano .env
```

Fill in `.env` (the file has comments too):

| Variable | What to write |
| --- | --- |
| `DB_PASSWORD` | A long random password; generate with `openssl rand -base64 32` |
| `ALAN_ADI` | `<subdomain>.duckdns.org` |
| `KOC_UID` | The number you got from `id -u` above |
| `ACME_EMAIL` | Optional; e-mail for certificate notices |
| `GUNLUK_SUNUCUDA` | Leave `0` for now (see the end of step 12) |

`DB_NAME` and `DB_USER` can keep their provided values.

Check the folders and their ownership (if it complains, run the `chown` command it prints):
```bash
/srv/kocai/deploy/hazirla.sh
```
Why: the backend container can write to `veri/` only as the `KOC_UID` user; with a mismatch, package loading and
backups would fail silently.

## 8. Start the app

**[SERVER]**
```bash
cd /srv/kocai
docker compose -f compose.sunucu.yml up -d --build
```
The first build (ARM, including torch) can take a long time. When done, check with
`docker compose -f compose.sunucu.yml ps` (db, backend, web, yedek should be running). Until the database tables
are created in step 9 you may see the backend restart a few times (`Restarting`) or database errors in its log;
this is normal and settles after step 9. In a browser,
`https://<subdomain>.duckdns.org/api/v2/health` should return `{"ok": true}` with no certificate warning
(the certificate is obtained within a few minutes).

## 9. First database setup

On the server only `hesap` (accounts, watchlists, etc.) has its own migration track; `core` (player data) comes
from the home computer. On first setup both tracks need their empty tables (so the first delivery can swap `core`).

**[SERVER]**
```bash
cd /srv/kocai
docker compose -f compose.sunucu.yml exec backend python migrate.py --ilk-kurulum
```
Afterwards, `python migrate.py` on the server looks only at the `hesap` track on its own (see [bakim.md](bakim.md)).

## 10. Copy your home account data once (optional)

If you already used accounts and watchlists at home, you can move them to the server once. This **rewrites** the
server's `hesap` schema from scratch, so do it before giving the admin a password (step 11) and before the first
delivery. If you have nothing to move, skip this step.

**[HOME]** (for `<DB_USER>`, `<DB_NAME>` and the port, see `DB_USER`, `DB_NAME`, `DB_PORT` in `backend/.env`;
PostgreSQL 17 tools are assumed at the default path, otherwise point to them with `PG_DUMP` in `.env`):
```powershell
& "C:\Program Files\PostgreSQL\17\bin\pg_dump.exe" -h 127.0.0.1 -p <DB_PORT> -U <DB_USER> -d <DB_NAME> -n hesap -Fc -f $env:TEMP\hesap_ev.dump
scp -i $HOME\.ssh\kocai_ed25519 $env:TEMP\hesap_ev.dump ubuntu@<server-ip>:/srv/kocai/
```

**[SERVER]**
```bash
cd /srv/kocai
docker compose -f compose.sunucu.yml stop backend
docker compose -f compose.sunucu.yml exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < hesap_ev.dump
docker compose -f compose.sunucu.yml start backend
docker compose -f compose.sunucu.yml exec backend python migrate.py --iz hesap
rm hesap_ev.dump
```
The backend is stopped during the restore (so the app never sees half-written data while the schema is dropped and
rewritten). The `migrate.py` command applies any account migrations added after the dump. (No foreign key goes from the `hesap`
schema to `core`, so the restore works even while `core` is still empty.)

## 11. Admin account

`--ilk-kurulum` creates the `yonetici` (admin) account with an unusable password (if you did step 10, your home
account arrives instead). Give it a temporary password:

**[SERVER]**
```bash
docker compose -f compose.sunucu.yml exec backend python -m hesap.cli gecici-sifre yonetici
```
The password is printed once and not stored. Sign in at `https://<subdomain>.duckdns.org/giris` as `yonetici` with
it; the first login forces you to set a new password. Create coach accounts on the **Hesaplar** (Accounts) page.

## 12. First delivery from home to the server

**[HOME]** Add to `backend/.env` (this file is not committed):

```
SUNUCU_SSH=ubuntu@<server-ip>
SUNUCU_DIZIN=/srv/kocai
SUNUCU_SSH_ANAHTAR=~/.ssh/kocai_ed25519
```
`SUNUCU_SSH` is required; the other two show the defaults, change them if yours differ.
On the first connection with the key the server fingerprint is asked: connect once by hand,
`ssh -i $HOME\.ssh\kocai_ed25519 ubuntu@<server-ip>`, and answer `yes` (the automatic delivery cannot answer questions).

Then, in the `backend` folder (virtual environment active):
```powershell
python -m dagitim.gonder
```
This prepares the package (core dump, files, changed models, code), copies it to the server, loads it there with
`deploy/yukle.sh`, and pulls the server's backups into `data_lake/sunucu_yedek/` at home. The first package is
hundreds of MB, so it takes a while. To only try it: `python -m dagitim.gonder --kuru` (no network; just prepares
the package); to send without code: `--kodsuz`.

When it finishes, open the **Sistem** (System) page as admin (`/yonetim/sistem`): "Son gönderim" (last delivery)
should show Başarılı (success). Log file: `backend\data_lake\logs\gonderim_<YYYYMMDD_HHMM>.log` (the server's
output is written there too). The server-side load log: `/srv/kocai/loglar/yukle_<package>.log`. If the connection
drops during the load, the load still runs to the end on the server; its result shows on the System page.

For a package with code, the server in order: verifies the code and builds the images (live data does not change yet;
if the build fails the previous code is put back), swaps `core`, starts the backend with the new code, takes a
`hesap` backup and applies account migrations (`migrate.py --iz hesap`), then generates events.

Optional: if you verify that the server can reach sites such as Transfermarkt/FotMob, set `GUNLUK_SUNUCUDA=1` in
`/srv/kocai/.env` to run the daily light update on the server (then `docker compose -f compose.sunucu.yml up -d`).
If not verified, keep `0`: with `0` the server sends no requests to TM/FotMob at all (the daily update scheduler does
not start), so the "Son günlük güncelleme" (last daily update) card on the System page shows the "Henüz çalışmadı"
(has not run yet) warning; that is expected.

## 13. Weekly automatic task (at home)

**[HOME]** PowerShell in the `backend` folder:
```powershell
.\dagitim\kur_gorev.ps1
```
This registers a Windows task named "KOC AI haftalik" with two triggers:

- Every Saturday at 14:00.
- At user logon (if the computer was off at that time, or a scan was left half done): if this week's scan and
  delivery are already done it exits immediately; if the scan was left half done it resumes from where it stopped; if
  the scan completed but the delivery failed (e.g. the server was unreachable) it skips the scan and retries only the
  delivery. Markers: `data_lake/haftalik_gorev.son` (scan done) and `data_lake/haftalik_gorev.gonderildi` (delivery
  succeeded).

The task does not start between 00:00 and 08:00 (it waits until 08:00), waits for the network, and runs at most
18 hours. It runs only while you are logged in (no password is stored). It opens no console window (it runs with
`pythonw.exe`); follow progress in `backend\data_lake\logs\haftalik_gorev_<date>.log`. To try it by hand:
`Start-ScheduledTask -TaskName "KOC AI haftalik"`. To remove it: `.\dagitim\kur_gorev.ps1 -Kaldir`.

## 14. Final checklist

- [ ] `https://<subdomain>.duckdns.org` opens from a phone too, certificate valid.
- [ ] Signed in as `yonetici`, password changed.
- [ ] On the System page "Son gönderim" shows success; "Son yedek" appears after the first 03:00.
- [ ] A coach account was created and the [coach guide](../kilavuz/coach.md) given to them.
- [ ] A budget alert is set in Oracle (Billing > Budgets; a low threshold such as 1 USD if you want to stay free).
- [ ] `sudo sshd -T | grep passwordauthentication` prints `passwordauthentication no` (step 4).

### Checks before and after the first delivery

- [ ] **[HOME]** Before the first delivery, try the package without network: `python -m dagitim.gonder --kuru`. Then
  check that the dump is readable and contains the `core` tables (`<package>`: the newest folder under
  `backend\data_lake\dagitim\`):
  ```powershell
  & "C:\Program Files\PostgreSQL\17\bin\pg_restore.exe" -l backend\data_lake\dagitim\<package>\core.dump | Select-Object -First 20
  ```
- [ ] **[SERVER]** The login attempt limit cannot be bypassed with a fake `X-Forwarded-For`: even with a different fake
  IP on each request, the 11th wrong login must return `429` (the limit works on the real connection IP; the first 10
  return `401`). The test user stays locked for 15 minutes from this IP, which is harmless.
  ```bash
  for i in $(seq 1 11); do
    curl -s -o /dev/null -w '%{http_code}\n' -H "X-Forwarded-For: 1.2.3.$i" -H 'Content-Type: application/json' \
      -d '{"username":"xff-deneme","password":"yanlis"}' https://<subdomain>.duckdns.org/api/v2/auth/login
  done
  ```
- [ ] **[SERVER]** No server errors: `docker compose -f compose.sunucu.yml logs backend | grep -c "Exception in ASGI"`
  must be `0` (these errors now also appear under "Son hatalar" (recent errors) on the System page).
- [ ] **[SERVER]** With `GUNLUK_SUNUCUDA=0` the server sends no requests to TM/FotMob: `grep "zamanlayıcı başlatılmadı"
  veri/data_lake/logs/api.log` must find a line, and `grep -i -E "transfermarkt|fotmob" veri/data_lake/logs/api.log`
  must show no request lines (except a manually run access test).
