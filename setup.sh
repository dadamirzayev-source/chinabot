#!/bin/bash
# Установка и автозапуск бота заказов
set -e
cd ~/chinabot
echo ""
echo "=== Настройка бота ==="
read -rp "1) Вставьте токен бота от @BotFather: " TOKEN
read -rp "2) Ваш Telegram ID (от @userinfobot): " ADMIN
read -rp "3) Ваш username для клиентов (например @ali): " MANAGER
cat > .env <<EOF
BOT_TOKEN=$TOKEN
ADMIN_IDS=$ADMIN
ADMIN_CHAT_ID=$ADMIN
MANAGER_CONTACT=$MANAGER
EOF
chmod 600 .env
echo "=== Установка (1–2 минуты) ==="
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip > /dev/null
python3 -m venv venv
venv/bin/pip install -q --upgrade pip
venv/bin/pip install -q -r requirements.txt
cat > /etc/systemd/system/chinabot.service <<EOF
[Unit]
Description=China order bot
After=network.target

[Service]
WorkingDirectory=$HOME/chinabot
ExecStart=$HOME/chinabot/venv/bin/python bot.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable chinabot > /dev/null 2>&1
systemctl restart chinabot
sleep 5
echo ""
if systemctl is-active --quiet chinabot; then
  echo "✅ ГОТОВО! Бот работает. Напишите ему в Telegram /start"
else
  echo "❌ Ошибка. Скопируйте текст ниже и отправьте Claude:"
  journalctl -u chinabot -n 30 --no-pager
fi
