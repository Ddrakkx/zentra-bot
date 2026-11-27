# -*- coding: utf-8 -*-
"""Забирає оновлення Zentra Bot з GitHub і кладе поруч — як deploy-pull у Gold Auto та Volt Master.

Порівнює кожен файл у репозиторії з тим, що лежить поруч (за git-хешем),
і завантажує тільки змінене. Перед заміною робить копію старого в deploy-backup.
Для .py перевіряє синтаксис — зламане не ставить. Якщо оновився requirements.txt —
оновлює залежності у .venv. При зміні коду бота робить перезапуск через restart.bat.
Про кожне оновлення пише в Telegram від імені @ZentraUa_bot.

.env, leads.db і логи не чіпає ніколи.

Ключі в .env:
  GH_REPO         Ddrakkx/zentra-bot
  GH_TOKEN        токен (потрібен лише для приватного репозиторію)
  GH_BRANCH       гілка, за замовчуванням main
  DEPLOY_CHAT_ID  куди писати про оновлення (якщо порожньо — перший чат з ADMIN_CHAT_IDS)

Запуск: python deploy-pull.py [--dry]. Ставить у Планувальник install.bat, раз на 5 хвилин.
"""
import datetime
import hashlib
import io
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(HERE, '.env')
LOG_PATH = os.path.join(HERE, 'deploy-pull.log')
ETAG_PATH = os.path.join(HERE, 'deploy-pull.etag')
LOG_MAX_BYTES = 1024 * 1024
BACKUP_DIR = os.path.join(HERE, 'deploy-backup')

# Файли репозиторію, які не потрібні на бойовому сервері
SKIP = ('.gitignore', '.gitattributes', 'README.md', 'HANDOFF.md', 'run.bat', '.env.example')
# Живуть тільки на сервері — ніколи не перезаписуємо
NEVER = ('.env', 'leads.db', 'bot.log', 'deploy-pull.log', 'deploy-pull.etag')
RESTART_TRIGGERS = {'bot.py', 'handlers.py', 'keyboards.py', 'config.py', 'db.py', 'requirements.txt'}


def log(msg):
    line = '[%s] %s' % (datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'), msg)
    try:
        print(line)
    except Exception:
        pass
    try:
        if os.path.exists(LOG_PATH) and os.path.getsize(LOG_PATH) > LOG_MAX_BYTES:
            os.replace(LOG_PATH, LOG_PATH + '.1')
        with io.open(LOG_PATH, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def load_env(path):
    env = {}
    if os.path.exists(path):
        with io.open(path, 'r', encoding='utf-8-sig') as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith('#'):
                    continue
                m = s.split('=', 1)
                if len(m) == 2:
                    env[m[0].strip()] = m[1].strip()
    return env


def send_tg(env, text):
    """Пише про оновлення в DEPLOY_CHAT_ID або перший чат з ADMIN_CHAT_IDS."""
    token = env.get('BOT_TOKEN')
    chat = env.get('DEPLOY_CHAT_ID')
    if not chat:
        raw_admins = env.get('ADMIN_CHAT_IDS', '')
        for part in raw_admins.split(','):
            if part.strip():
                chat = part.strip()
                break
    if not (token and chat):
        return False
    payload = {
        'chat_id': chat,
        'text': text,
        'parse_mode': 'HTML',
        'disable_web_page_preview': True,
    }
    thread_id = env.get('ADMIN_THREAD_ID', '').strip()
    if thread_id and not env.get('DEPLOY_CHAT_ID'):
        payload['message_thread_id'] = int(thread_id)

    body = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        'https://api.telegram.org/bot%s/sendMessage' % token,
        data=body,
        headers={'Content-Type': 'application/json'},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return bool(json.loads(r.read()).get('ok'))
    except Exception as e:
        log('Telegram: %s' % e)
        return False


def git_hash(blob):
    """Той самий хеш, що показує GitHub у полі sha."""
    h = hashlib.sha1()
    h.update(b'blob %d\0' % len(blob))
    h.update(blob)
    return h.hexdigest()


def to_lf(blob):
    """Git зберігає текст з LF — локальний файл приводимо до LF перед хешуванням."""
    if b'\x00' in blob:
        return blob
    return blob.replace(b'\r\n', b'\n')


def for_disk(name, blob):
    """.bat на Windows пишемо з CRLF — з LF cmd подекуди ламає розбір."""
    if name.lower().endswith('.bat'):
        return blob.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    return blob


def api(env, path, raw=False, etag=None):
    url = 'https://api.github.com/repos/%s/%s' % (env.get('GH_REPO', ''), path)
    req = urllib.request.Request(url)
    if env.get('GH_TOKEN'):
        req.add_header('Authorization', 'Bearer ' + env['GH_TOKEN'])
    if etag:
        req.add_header('If-None-Match', etag)
    req.add_header('Accept', 'application/vnd.github.raw' if raw else 'application/vnd.github+json')
    req.add_header('User-Agent', 'zentra-bot-deploy')
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
        new_etag = r.headers.get('ETag')
    if raw:
        return data
    return json.loads(data.decode('utf-8')), new_etag


def main():
    dry = '--dry' in sys.argv
    env = load_env(ENV_PATH)
    if not env.get('GH_REPO'):
        log('У .env немає GH_REPO — нічого не роблю')
        return
    branch = env.get('GH_BRANCH') or 'main'

    cur_etag = None
    if not dry and os.path.exists(os.path.join(HERE, 'bot.py')) and os.path.exists(ETAG_PATH):
        try:
            with io.open(ETAG_PATH, 'r', encoding='utf-8') as f:
                cur_etag = f.read().strip() or None
        except Exception:
            cur_etag = None

    try:
        items, new_etag = api(env, 'contents?ref=%s' % branch, etag=cur_etag)
    except urllib.error.HTTPError as e:
        if e.code == 304:
            log('Змін немає (304)')
            return
        log('Не прочитав репозиторій: %s' % e)
        return
    except Exception as e:
        log('Не прочитав репозиторій: %s' % e)
        return

    updated, failed = [], []
    need_pip = False
    need_restart = False

    for it in items:
        if it.get('type') != 'file':
            continue
        name = it['name']
        if name in SKIP or name in NEVER:
            continue

        local = os.path.join(HERE, *name.split('/'))
        if os.path.exists(local):
            with open(local, 'rb') as f:
                cur = f.read()
            if git_hash(to_lf(cur)) == it['sha']:
                continue
        else:
            cur = None

        try:
            blob = api(env, 'contents/%s?ref=%s' % (name, branch), raw=True)
        except Exception as e:
            failed.append('%s: не завантажився (%s)' % (name, e))
            continue

        if name.lower().endswith('.py'):
            try:
                compile(blob.decode('utf-8'), name, 'exec')
            except Exception as e:
                failed.append('%s: синтаксична помилка, не оновлюю (%s)' % (name, e))
                continue

        if dry:
            updated.append('%s — оновився б (%s байт)' % (name, len(blob)))
            continue

        if cur is not None:
            os.makedirs(BACKUP_DIR, exist_ok=True)
            bak = os.path.join(
                BACKUP_DIR,
                '%s.%s' % (name.replace('/', '_'), datetime.datetime.now().strftime('%Y%m%d_%H%M%S')),
            )
            try:
                with open(bak, 'wb') as f:
                    f.write(cur)
            except Exception as e:
                log('Копію %s не зробив: %s' % (name, e))

        try:
            with open(local, 'wb') as f:
                f.write(for_disk(name, blob))
        except Exception as e:
            failed.append('%s: не записався (%s)' % (name, e))
            continue

        updated.append('%s (%s байт)' % (name, len(blob)))
        log('Оновлено %s' % name)
        if name == 'requirements.txt':
            need_pip = True
        if name in RESTART_TRIGGERS:
            need_restart = True

    if not dry and need_pip:
        pip_exe = os.path.join(HERE, '.venv', 'Scripts', 'pip.exe')
        if os.path.exists(pip_exe):
            try:
                subprocess.check_call([pip_exe, 'install', '-q', '-r', os.path.join(HERE, 'requirements.txt')])
                updated.append('залежності .venv оновлено')
            except Exception as e:
                failed.append('pip install не вдався: %s' % e)

    if not dry and need_restart:
        try:
            subprocess.Popen(
                [os.path.join(HERE, 'restart.bat')],
                cwd=HERE,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=0x08000000 | 0x00000008,
            )
            updated.append('бот перезапущено')
        except Exception as e:
            failed.append('перезапуск не вийшов: %s' % e)

    if not dry and not failed and new_etag:
        try:
            with io.open(ETAG_PATH, 'w', encoding='utf-8') as f:
                f.write(new_etag)
        except Exception:
            pass

    if not updated and not failed:
        log('Змін немає')
        if dry:
            print('(змін немає)')
        return

    t = []
    if updated:
        t.append('✅ <b>Zentra Bot оновлено з GitHub</b>\n\n' + '\n'.join('• %s' % x for x in updated))
    if failed:
        t.append('⚠️ <b>Не оновилось</b>\n\n' + '\n'.join('• %s' % x for x in failed))
    text = '\n\n'.join(t)
    if dry:
        print(text)
        return
    send_tg(env, text)


if __name__ == '__main__':
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    except Exception:
        pass
    try:
        main()
    except Exception as e:
        log('ФАТАЛЬНО: %s: %s' % (type(e).__name__, e))
        sys.exit(1)
