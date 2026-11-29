# Лента: SMM-студия (как это работает и как подключить соцсети)

Открыть: `uvicorn app.main:app --reload`, затем http://localhost:8000/studio.html

## Что делает
1. Вы описываете бизнес один раз.
2. Gemini придумывает посты (темы, тексты, хэштеги) под нишу, аудиторию и тон, Imagen рисует картинки.
3. Посты публикуются в Instagram и Facebook по расписанию (Graph API).
4. Бот отвечает на сообщения людей из директа. Ответы берутся из знаний о вашем бизнесе (RAG), а если ответа нет, заявка уходит менеджеру.

## Режимы
| Переменная | Значение |
|---|---|
| `PROVIDER=local` | оффлайн-демо: шаблонные тексты и простые картинки, без облака |
| `PROVIDER=vertex` + `GCP_PROJECT` | настоящие тексты Gemini и картинки Imagen |
| `PUBLISH_MODE=dry-run` | публикация имитируется (по умолчанию, безопасно) |
| `PUBLISH_MODE=meta` | реальная публикация через Meta Graph API |
| `AUTO_APPROVE=true` | посты сразу одобрены, без ручной проверки |
| `AUTOPILOT=true` | раз в минуту: если очередь пуста, планирует новую неделю и публикует всё, что подошло по времени |

## Подключение Instagram и Facebook
1. Нужны Instagram Business или Creator аккаунт, привязанный к Facebook-странице.
2. Создайте приложение на developers.facebook.com. Права: `pages_manage_posts`, `pages_read_engagement`, `pages_messaging`, `instagram_basic`, `instagram_content_publish`, `instagram_manage_messages`.
   Для чужих аккаунтов Meta требует App Review и проверку бизнеса. На ваших собственных аккаунтах работает сразу в режиме разработки.
3. Получите долгоживущий токен страницы и заполните `.env`:
```
PUBLISH_MODE=meta
META_PAGE_ID=...
META_IG_USER_ID=...
META_PAGE_TOKEN=...
META_VERIFY_TOKEN=любая-строка
META_APP_SECRET=...
PUBLIC_BASE_URL=https://ваш-публичный-адрес
```
4. Meta сама скачивает картинки, поэтому `PUBLIC_BASE_URL` должен быть публичным https (для проверки: `ngrok http 8000`, Cloud Run или Cloud Storage).
5. Вебхук для бота: в приложении Meta укажите `https://ваш-адрес/smm/webhook` и тот же `META_VERIFY_TOKEN`, подпишитесь на `messages`.
