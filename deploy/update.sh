#!/usr/bin/env bash
# Обновить бота до последней версии из GitHub:  bash /opt/flowerbot/deploy/update.sh
# С флагом --auto (так его запускает таймер каждые 5 минут) — молчит, если обновлений нет.
# Ключи (.env) и история переписок (flowerbot.db) не трогаются.
set -uo pipefail   # без -e: одна ошибка (например, pip) НЕ должна помешать перезапуску бота
cd /opt/flowerbot
git fetch -q origin main || { echo "git fetch не удался — выходим"; exit 0; }
if [ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ]; then
  [ "${1:-}" = "--auto" ] || echo "Уже последняя версия ✅"
  exit 0
fi
git reset -q --hard origin/main
{
# Таймер проверки: каждые 20 с вместо 5 мин (правится один раз, сам).
T=/etc/systemd/system/flowerbot-update.timer
if [ -f "$T" ] && ! grep -q "OnUnitActiveSec=20s" "$T"; then
  sed -i 's/^OnUnitActiveSec=.*/OnUnitActiveSec=20s/; /^AccuracySec=/d; s/^Description=.*/Description=Check GitHub for bot updates every 20 seconds/' "$T"
  sed -i '/^OnUnitActiveSec=/a AccuracySec=1s' "$T"
  systemctl daemon-reload; systemctl restart flowerbot-update.timer
fi
# Зависимости ставим только если поменялись списки (pip долгий). Если что-то пошло не так — всё равно перезапускаем.
if git diff --name-only ORIG_HEAD HEAD 2>/dev/null | grep -q '^requirements'; then
  .venv/bin/pip install -q -r requirements.txt -r requirements-extra.txt || echo "⚠️ pip: предупреждение, продолжаем"
fi
systemctl restart flowerbot
echo "Обновлено ✅ $(git log -1 --format='%h %s')"
exit 0
}
