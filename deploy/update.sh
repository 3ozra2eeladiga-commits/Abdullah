#!/usr/bin/env bash
# Обновить бота до последней версии из GitHub:  bash /opt/flowerbot/deploy/update.sh
# С флагом --auto (так его запускает таймер каждые 5 минут) — молчит, если обновлений нет.
# Ключи (.env) и история переписок (flowerbot.db) не трогаются.
set -uo pipefail   # без -e: одна ошибка (например, pip) НЕ должна помешать перезапуску бота
cd /opt/flowerbot
# Сторож: бот не отвечает 3 проверки подряд (~1 мин) — перезапускаем сами, без людей. Запись — в health.log (без переписок).
# только что запущенного бота не трогаем 5 минут (он ещё стартует)
since=$(systemctl show flowerbot -p ActiveEnterTimestamp --value 2>/dev/null); up=999999
[ -n "$since" ] && up=$(( $(date +%s) - $(date -d "$since" +%s 2>/dev/null || echo 0) ))
code=200; [ "$up" -ge 300 ] && code=$(curl -s -o /dev/null -m 8 -w "%{http_code}" http://127.0.0.1:8080/ 2>/dev/null || echo 000)
if [ "$code" = "000" ] || [ "${code:0:1}" = "5" ]; then
  n=$(( $(cat /tmp/flowerbot-fails 2>/dev/null || echo 0) + 1 )); echo $n > /tmp/flowerbot-fails
  if [ $n -ge 3 ]; then
    echo 0 > /tmp/flowerbot-fails
    oom=$(journalctl -k --since "-30 min" 2>/dev/null | grep -ci "out of memory\|oom-kill" || true)
    echo "$(date '+%F %T') перезапуск: ответ=$code; память свободно=$(free -m | awk '/Mem/{print $7}')МБ; диск свободно=$(df -h /opt | awk 'NR==2{print $4}'); oom=$oom" >> health.log
    tail -n 50 health.log > health.log.t && mv health.log.t health.log
    systemctl restart flowerbot
  fi
else
  echo 0 > /tmp/flowerbot-fails
fi
# Тур живёт в своём репозитории novyi-kvartal-tour (приватный; сервер читает его своим deploy-ключом через порт 443).
# Скачан — Caddy отдаёт тур оттуда (через ссылку /opt/nk-tour-live); нет — по-старому из tour2 этого репозитория.
TK=/root/.ssh/nk_tour; TD=/opt/nk-tour; TL=/opt/nk-tour-live
mkdir -p /root/.ssh; [ -f $TK ] || ssh-keygen -q -t ed25519 -N "" -C "server-nk-tour-read" -f $TK
cp $TK.pub /opt/flowerbot/tour-key.pub 2>/dev/null
GS="ssh -i $TK -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o BatchMode=yes -o ConnectTimeout=10"
U=ssh://git@ssh.github.com:443/3ozra2eeladiga-commits/novyi-kvartal-tour.git
if [ ! -d $TD/.git ]; then
  rm -rf $TD.tmp; GIT_SSH_COMMAND="$GS" timeout 900 git clone -q --depth 1 $U $TD.tmp >/dev/null 2>&1 && mv $TD.tmp $TD && echo "$(date '+%F %T') тур скачан из своего репозитория" >> health.log
  rm -rf $TD.tmp
else
  (cd $TD && GIT_SSH_COMMAND="$GS" timeout 300 git fetch -q --depth 1 origin main 2>/dev/null && [ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ] && git reset -q --hard origin/main)
fi
want=/opt/flowerbot/tour2; [ -f $TD/tour2.js ] && want=$TD
[ "$(readlink $TL 2>/dev/null)" = "$want" ] || ln -sfn $want $TL
# Тестовая версия тура: ветка test → /opt/nk-tour-test → https://…/preview/tour2-test/ (сначала смотрим там, потом выкладываем людям)
TT=/opt/nk-tour-test
if [ ! -d $TT/.git ]; then
  rm -rf $TT.tmp; GIT_SSH_COMMAND="$GS" timeout 900 git clone -q --depth 1 --branch test $U $TT.tmp >/dev/null 2>&1 && mv $TT.tmp $TT
  rm -rf $TT.tmp
else
  (cd $TT && GIT_SSH_COMMAND="$GS" timeout 300 git fetch -q --depth 1 origin test 2>/dev/null && [ "$(git rev-parse HEAD)" != "$(git rev-parse FETCH_HEAD)" ] && git reset -q --hard FETCH_HEAD)
fi
# Тур отдаёт сам Caddy (deploy/caddy-tour2.caddy). Подключаем один раз; проверяем, что тур открывается, иначе возвращаем как было.
C=/etc/caddy/Caddyfile; INC=/opt/flowerbot/deploy/caddy-tour2.caddy
if [ -f "$C" ] && [ -f "$INC" ] && ! grep -q "caddy-tour2.caddy" "$C" && [ ! -f /opt/flowerbot/.caddy-tour2-failed ]; then
  cp "$C" "$C.bak"
  awk -v inc="$INC" '{print} !done && /\{[[:space:]]*$/ {print "    import " inc; done=1}' "$C.bak" > "$C"
  D=$(awk 'NF{print $1; exit}' "$C.bak")
  ok=0
  if caddy validate --config "$C" --adapter caddyfile >/dev/null 2>&1 && systemctl reload caddy; then
    sleep 2
    t=$(curl -sk -o /dev/null -w "%{http_code}" -m 10 --resolve "$D:443:127.0.0.1" "https://$D/preview/tour2/tour2.js" || echo 000)
    [ "$t" = "200" ] && ok=1
  fi
  if [ $ok = 1 ]; then echo "$(date '+%F %T') тур теперь отдаёт Caddy напрямую" >> health.log
  else cp "$C.bak" "$C"; systemctl reload caddy; echo "$(date '+%F %T') Caddy для тура не получилось (ответ=${t:-нет}) — вернул как было" >> health.log; touch /opt/flowerbot/.caddy-tour2-failed; fi
fi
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
if [ -f "$C" ] && grep -q "caddy-tour2.caddy" "$C" && git diff --name-only ORIG_HEAD HEAD 2>/dev/null | grep -q "^deploy/caddy-tour2.caddy$"; then
  systemctl reload caddy
fi
# Зависимости ставим только если поменялись списки (pip долгий). Если что-то пошло не так — всё равно перезапускаем.
if git diff --name-only ORIG_HEAD HEAD 2>/dev/null | grep -q '^requirements'; then
  .venv/bin/pip install -q -r requirements.txt -r requirements-extra.txt || echo "⚠️ pip: предупреждение, продолжаем"
fi
# только тур, документы, идеи, заметки — бота НЕ перезапускаем (файлы тура отдаются сразу, без перезапуска)
if git diff --name-only ORIG_HEAD HEAD 2>/dev/null | grep -qvE '^(tour2/|docs/|ideas/|[^/]*\.md$|tour2-android-help\.html$)'; then
  systemctl restart flowerbot
fi
echo "Обновлено ✅ $(git log -1 --format='%h %s')"
exit 0
}
