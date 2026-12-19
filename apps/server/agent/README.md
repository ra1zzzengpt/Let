# Let server agent

Небольшой read-only агент для сервера: отдаёт JSON с CPU, RAM, swap, дисками,
сетью, температурой, uptime и списком Docker-контейнеров. Нужен для виджета
`custom/ssh` в Waybar: по одному TCP-подключению к SSH такую информацию получить
нельзя.

Зависимостей нет: только Python standard library. Образ собирается из
`python:3.12-alpine`, работает в Docker и читает статистику хоста через
read-only bind mounts.

## Сборка и запуск

На сервере из каталога репозитория:

```sh
cd apps/server/agent
python3 manage.py init    # создаёт .env с уникальным токеном и правами 600
python3 manage.py up      # собирает образ и запускает в фоне
python3 manage.py status
python3 manage.py logs
```

Нужны Python 3 и Docker с Compose. Registry не требуется. Повторный `init`
сохраняет существующий .env. Для обновления после git pull снова выполни `up`;
для остановки — `python3 manage.py down`. Адрес и порт меняются в `.env`.
Токен для сопряжения Waybar находится в `.env` (AGENT_TOKEN).
Можно использовать Compose напрямую: `docker compose up -d --build`.

Агент слушает `AGENT_PORT` (по умолчанию `8787`) и публикует этот же порт на
хосте; именно его нужно пробрасывать на роутере/файрволе. Проверка:

```sh
set -a; . ./.env; set +a
curl -fsS -H "Authorization: Bearer $AGENT_TOKEN" \
  "http://127.0.0.1:${AGENT_PORT:-8787}/api/v1/status" | python3 -m json.tool
```

Если сервер должен быть доступен только с ноутбука, не открывай порт в интернет:
оставь firewall/security group на IP ноутбука или используй WireGuard/Tailscale.

Совсем без открытого порта можно ходить через SSH-туннель: поставь в `.env`
`AGENT_BIND=127.0.0.1`, запусти на ноутбуке
`ssh -N -L 8787:127.0.0.1:8787 server`, а в `ssh.json` укажи
`"agent_url": "http://127.0.0.1:8787"`.

## Настройка Waybar

`agent_url` — это HTTP-адрес самого агента, а не SSH: обычно
`http://сервер:8787`. Поля `host` и `port` остаются для старой проверки SSH
banner: она показывается, если агент недоступен и `fallback` не выключен.

Самый простой способ — сопряжение одной командой на ноутбуке:

```sh
python3 ~/.config/waybar/server_status.py --pair http://server.example.org:8787
```

Команда спросит токен (ввод не отображается), проверит агент и запишет
`~/.config/waybar/ssh.json` и `~/.config/waybar/agent.token` с правами `600`.
Токен больше не нужно вставлять в JSON. Проверка без запуска Waybar:

```sh
python3 ~/.config/waybar/server_status.py --check
```

Если конфиг нужно создать вручную, используй образец
[`ssh.example.json`](../../../dots/hyprland/config/waybar/ssh.example.json):

```json
{
  "host": "server.example.org",
  "port": 22,
  "agent_url": "http://server.example.org:8787",
  "token": "тот-же-токен-что-в-.env",
  "verify_tls": true,
  "fallback": true,
  "timeout": 3
}
```

Вместо `token` можно указать `"token_file": "agent.token"` и положить токен в
этот файл рядом с `ssh.json` (так делают `--pair` и Let), либо
`"token_command": "pass show homelet-agent"` или переменную окружения
`HOMELET_AGENT_TOKEN`. Порядок: `token`, затем `token_file`, затем
`token_command`, затем переменная окружения. Для файла и `ssh.json` нужны права
`600`.

Перезапусти Waybar или дождись следующего интервала (15 секунд). В панели будет
примерно ` 12%  󰍛 34%  󰡨 4`; клик открывает подробный поп-ап с загрузкой по
ядрам, дисками, сетью и контейнерами. `--pretty` и `--raw` у
`server_status.py` удобны для отладки:

```sh
python3 ~/.config/waybar/server_status.py --pretty
python3 ~/.config/waybar/server_status.py --raw
```

Let спрашивает URL и токен агента на шаге «Ваши данные» и сам создаёт
`ssh.json` и `agent.token`. Поля можно оставить пустыми, если агент не нужен.

## Что отдаётся

`GET /api/v1/status` с заголовком `Authorization: Bearer <token>`:

| Раздел | Содержимое |
| --- | --- |
| `host` | hostname, ОС, kernel, архитектура, uptime, load average, процессы |
| `cpu` | модель, число ядер, общая и по-ядерная загрузка, температуры |
| `memory` | RAM, available, buffers, cached, swap, проценты |
| `disk` | смонтированные файловые системы, занятое место и процент |
| `network` | интерфейсы, счётчики и текущая скорость RX/TX |
| `docker` | версия, running/paused/stopped, контейнеры, образы, health, compose project/service, порты |
| `agent` | версия, время сбора и интервал сэмплирования |

`GET /healthz` не требует токена и используется healthcheck-ом. `GET /` отдаёт
короткую справку о версии и endpoint-ах.

## Переменные

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `AGENT_TOKEN` | — | Токен. Нужен `AGENT_TOKEN` или `AGENT_TOKEN_FILE` |
| `AGENT_TOKEN_FILE` | — | Файл с токеном (Docker secret); важнее `AGENT_TOKEN` |
| `AGENT_PORT` | `8787` | Порт HTTP |
| `AGENT_BIND` | `0.0.0.0` | Адрес прослушивания |
| `AGENT_INTERVAL` | `3` | Период сбора метрик, секунды (1–60) |
| `AGENT_PROC_ROOT` | `/host/proc` | Путь к `/proc` хоста |
| `AGENT_SYS_ROOT` | `/host/sys` | Путь к `/sys` хоста |
| `AGENT_HOST_ROOT` | `/host/root` | Корень хоста для `statvfs` |
| `AGENT_DOCKER_SOCKET` | `/var/run/docker.sock` | Unix-сокет Docker Engine API |
| `AGENT_ALLOW_ANONYMOUS` | — | `1` отключает токен; только для локальной отладки |

`AGENT_IMAGE` читает только `docker-compose.yml`: это имя образа, который ты
собрал и запушил (например, `ghcr.io/ВАШ_ЛОГИН/homelet-agent:latest`). По умолчанию используется локальная сборка `homelet-agent:local`. `AGENT_BIND` в compose задаёт адрес
публикации порта на хосте, а внутри контейнера агент слушает `AGENT_PORT`.

Токен можно не хранить в `.env`, а положить в файл и смонтировать его как
Docker secret:

```sh
mkdir -p secrets
printf '%s\n' "$(openssl rand -hex 32)" > secrets/homelet_agent_token
chmod 600 secrets/homelet_agent_token
```

В `.env` укажи `AGENT_TOKEN_FILE=/run/secrets/homelet_agent_token`, а в
`docker-compose.yml` раскомментируй строку `- ./secrets:/run/secrets:ro` в
разделе `volumes`. Файл имеет приоритет над `AGENT_TOKEN`.

## Как это устроено

`docker-compose.yml` монтирует host-каталоги только для чтения:

- `/proc` → `/host/proc` — CPU, память, load average, uptime, сеть, mounts;
- `/sys` → `/host/sys` — температуры и имена сетевых интерфейсов;
- `/` → `/host/root` — `statvfs` для дисков хоста и `/etc/os-release`;
- Docker socket → `/var/run/docker.sock` — список контейнеров через Docker API.

Контейнер работает с `read_only: true`, `no-new-privileges` и без собственного
хранилища. Docker API опрашивается напрямую по Unix-сокету, без CLI и без
`pip`-зависимостей. CPU и скорость сети считаются как дельта между сэмплами,
поэтому первый ответ уже содержит корректную загрузку за короткий стартовый
интервал.

## Безопасность

- Токен передаётся по обычному HTTP. Для доступа из интернета поставь reverse
  proxy с HTTPS или используй приватную сеть (WireGuard, Tailscale, SSH tunnel).
- Доступ к Docker socket фактически равен root на хосте. Не запускай агент на
  машине, где нельзя доверять этому контейнеру; лучше ограничь порт firewall-ом.
- Токен хранится в `.env` (или в файле Docker secret) и в
  `~/.config/waybar/agent.token` открытым текстом. `--pair` и Let выставляют
  права `600`; каталог Waybar должен быть доступен только пользователю. При
  желании `token_command` может брать токен из `pass` или `secret-tool`, не
  сохраняя его на диске в открытом виде.
- Агент ничего не пишет на диск и не принимает команды: только GET-запросы.

Если Docker-метрики не нужны, убери из compose монтирование
`DOCKER_SOCKET_PATH`; виджет покажет процент корневого диска вместо числа
контейнеров, а поп-ап — «Docker unavailable».

## Если что-то не работает

| Симптом | Что проверить |
| --- | --- |
| `401 agent token rejected` | Повтори `server_status.py --pair`; токен в `agent.token` совпадает с `.env`? |
| `cannot read token file` | Рядом с `ssh.json` есть `agent.token` с правами `600`? |
| `AGENT_TOKEN_FILE: ...` | Файл смонтирован в контейнер и путь в `.env` верный? |
| `Connection refused` | Контейнер запущен, порт не занят, firewall разрешает IP |
| `Docker unavailable: ... Permission denied` | Сокет смонтирован? Для rootless Docker задай `DOCKER_SOCKET_PATH` |
| Нет температур | Виртуалки и некоторые серверы не отдают thermal/hwmon; остальное работает |
| Показываются метрики контейнера, а не хоста | Проверь, что в compose остались mounts `/proc`, `/sys`, `/` |
| SELinux блокирует mounts | Добавь `,z` к volume (`/proc:/host/proc:ro,z`) или настрой политику |

Логи:

```sh
docker compose logs -f homelet-agent
```

## Без Git на сервере: перенос готового образа

На основном ПК (Docker должен быть запущен):

```sh
python3 apps/server/agent/package.py --output /tmp/homelet-agent-deploy.tar.gz
scp /tmp/homelet-agent-deploy.tar.gz user@server:/tmp/
```

Если Docker сообщает `permission denied` для `/var/run/docker.sock`, добавь
`--sudo` к команде `package.py`. Только команды Docker будут запущены через
sudo; итоговый архив останется собственностью пользователя.

Сборка должна соответствовать архитектуре сервера (например, оба x86_64).
Архив содержит образ, самостоятельный compose.yaml и помощник запуска.
Исходники и Git на сервере не нужны; нужны Docker Compose и Python 3.

На сервере:

```sh
mkdir -p ~/homelet-agent
cd ~/homelet-agent
tar -xzf /tmp/homelet-agent-deploy.tar.gz
docker load -i image.tar
python3 manage.py init
python3 manage.py up
python3 manage.py status
```

Для обновления повтори те же команды: `.env` не входит в архив, а `init`
не перезаписывает существующий файл. Для диагностики: `python3 manage.py logs`.
Volume `./config:/config` агенту не нужен: настройки передаются через `.env`,
история метрик не хранится. Системные mounts из Compose нужны для метрик хоста.

На ноутбуке, после установки дотсов:

```sh
python3 ~/.config/waybar/server_status.py --pair http://SERVER:8787
python3 ~/.config/waybar/server_status.py --check
```

Вставь значение `AGENT_TOKEN` из серверного `.env` в скрытый запрос токена.
Используй адрес сервера в своей LAN/VPN; при SSH-туннеле — localhost.
Затем в установщике дотсов укажи тот же URL и токен: они сохраняются для обновлений.
Клик по серверу в Waybar открывает панель метрик.
