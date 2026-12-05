# Бот для заказов из Китая: инструкция по запуску

## Что умеет бот

**Для клиента (узбекский и русский языки):**
1. При входе бот сразу спрашивает язык (🇺🇿 узбекский или 🇷🇺 русский). Сменить его можно в любой момент кнопкой «🌐 Язык» или командой /lang. Потом клиент нажимает «🛒 Новый заказ».
2. Присылает фото или ссылку на товар (1688, Taobao, Pinduoduo, AliExpress).
3. Пишет детали (размер, цвет, модель) текстом или 🎤 голосовым сообщением, затем количество и телефон.
4. Получает номер заказа, затем цену от вас с кнопками «Согласен» и «Отказываюсь».
5. Получает уведомления о смене статуса и видит свои заказы в разделе «📦 Мои заказы».
6. В любой момент может отправить боту голосовое с уточнением: оно сразу уходит вам с пометкой, к какому заказу относится.

**Для вас (администратора):**
- Каждый новый заказ приходит вам (или в группу) карточкой с кнопками.
- «💰 Отправить цену»: вы пишете цену текстом, и бот пересылает её клиенту.
- Кнопки статусов: Оплачен → Заказан в Китае → В пути → Прибыл → Выдан (или Отменён). Клиент получает уведомление при каждой смене.
- Команды:
  - `/orders` — список активных заказов
  - `/order 15` — карточка заказа №15 с кнопками
  - `/export` — все заказы файлом CSV (открывается в Excel)
  - `/myid` — узнать свой ID или ID группы

## Быстрая установка (одна команда)

На сервере Ubuntu под root выполните:

```bash
git clone https://github.com/dadamirzayev-source/chinabot ~/chinabot && bash ~/chinabot/setup.sh
```

Скрипт спросит токен бота, ваш Telegram ID и @username, всё установит и включит автозапуск.

**Обновление бота** после изменений в репозитории:

```bash
cd ~/chinabot && git pull && systemctl restart chinabot
```

## Ручной запуск за 5 шагов

### 1. Создайте бота
Напишите [@BotFather](https://t.me/BotFather) команду `/newbot`, придумайте имя и сохраните **токен**.

### 2. Узнайте свой ID
Напишите [@userinfobot](https://t.me/userinfobot), он пришлёт ваш ID.
Если хотите, чтобы заказы приходили в группу с сотрудниками: добавьте бота в группу, отправьте там `/myid` (после запуска) и возьмите «ID этого чата».

### 3. Арендуйте сервер
Подойдёт любой VPS на Ubuntu с 1 ГБ памяти (около $4–6 в месяц): Hetzner, DigitalOcean, Timeweb, Aeza и т.п.

### 4. Установите бота на сервер
Подключитесь к серверу по SSH и выполните:

```bash
sudo apt update && sudo apt install -y python3 python3-venv
mkdir ~/bot && cd ~/bot
# загрузите сюда файлы bot.py, requirements.txt, .env.example
python3 -m venv venv
venv/bin/pip install -r requirements.txt
cp .env.example .env
nano .env        # впишите токен, ID и контакт, затем Ctrl+O, Enter, Ctrl+X
venv/bin/python bot.py   # проверка: напишите боту /start, затем Ctrl+C
```

### 5. Включите автозапуск (чтобы бот работал 24/7)

```bash
sudo tee /etc/systemd/system/chinabot.service > /dev/null <<EOF
[Unit]
Description=China order bot
After=network.target

[Service]
WorkingDirectory=$HOME/bot
ExecStart=$HOME/bot/venv/bin/python bot.py
Restart=always
User=$USER

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now chinabot
sudo systemctl status chinabot     # должно быть «active (running)»
```

Перезапуск после изменений: `sudo systemctl restart chinabot`.

## Как изменить тексты
Все тексты лежат в начале `bot.py`, в словаре `T` (ключ `uz` — узбекский, `ru` — русский). Статусы заказов находятся в словаре `STATUSES`.

## Где хранятся заказы
В файле `orders.db` рядом с ботом. Периодически делайте его резервную копию или выгружайте заказы командой `/export`.
